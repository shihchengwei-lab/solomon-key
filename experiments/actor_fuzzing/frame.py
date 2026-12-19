"""R3: probe local operations in counterfactual bystander contexts."""

from collections import defaultdict
from functools import lru_cache
from random import Random

from goetia import bathin

from . import planner


def _scheduler(task, seed, actor_deck):
    model = task["model"]
    start, edges = model["start"], model["edges"]
    resources = task.get("resources") or {}
    actions = task.get("actions") or {}
    actors = task.get("actors") or {}
    projections = task.get("resource_observations") or {}
    events = list(dict.fromkeys(e for e in task["alphabet"] if e != "."))
    Random(seed).shuffle(events)
    tagged = [e for e in events if resources.get(e) is not None]
    keys = tuple(dict.fromkeys(resources[e] for e in tagged))
    if len(keys) < 2:
        return list(actor_deck)
    bit_maps = tuple({} for _ in range(5))
    width = bathin.WIDTH

    def bit(index, key):
        bits = bit_maps[index]
        return bits.setdefault(key, 1 << len(bits))

    def value(resource, state):
        return projections[resource][state]

    def changed(resource, at, nxt):
        return value(resource, at) != value(resource, nxt) if resource in projections else at != nxt

    @lru_cache(maxsize=120_000)
    def features(word):
        walked = cold = hot = observed = interaction = 0
        prepared = {}
        waiting = defaultdict(list)
        at = start
        for e in word:
            if e == ".":
                continue
            nxt = edges[at][e]
            walked |= bit(0, (at, e))
            target = resources.get(e)
            if target is not None:
                # A later action on the bystander establishes that we exercised
                # it again, not that the planner independently knows correctness.
                for frame in waiting.pop(target, ()):
                    observed |= bit(3, frame + (actions.get(e, e), changed(target, at, nxt)))
                if changed(target, at, nxt):
                    for other in keys:
                        if other == target:
                            continue
                        if other in projections and changed(other, at, nxt):
                            # An advertised legitimate shared effect is not
                            # a preservation contrast.
                            continue
                        local = repr(value(target, at)) if target in projections else (
                            prepared.get(target), model["observe"][at] != model["observe"][nxt])
                        key = (target, other, actors.get(e), actions.get(e, e), local)
                        if other in projections:
                            live = changed(other, start, at)
                            signature = repr(value(other, at))
                        else:
                            live = other in prepared
                            signature = prepared.get(other)
                        flag = bit(1, key)
                        if live:
                            hot |= flag
                            interaction |= bit(4, key + (signature,))
                            waiting[other].append(key + (signature,))
                        else:
                            cold |= flag
                    prepared[target] = actions.get(e, e)
            for other in tuple(prepared):
                if other != target and other in projections and changed(other, at, nxt):
                    prepared.pop(other)
            at = nxt
        return walked, cold, hot, observed, interaction

    def fold(rows):
        masks = (0,) * 5
        for row in rows:
            masks = tuple(a | b for a, b in zip(masks, row))
        return masks

    def rank(row):
        edge, cold, hot, observed, interaction = row
        return ((cold & hot).bit_count() * 8 + hot.bit_count() * 2
                + observed.bit_count() * 3 + interaction.bit_count(), edge.bit_count())

    actor_rows = [features(word) for word in actor_deck]
    reference = fold(actor_rows)[0]
    shortest = planner._shortest(model, events, width - 2)
    entries = list(shortest.items())
    for word in actor_deck:
        at, prefix = start, ""
        for e in word.replace(".", ""):
            if len(prefix) <= width - 2:
                entries.append((at, prefix))
            at = edges[at][e]
            prefix += e

    # Generate "prepare B -> operate A -> read/use B" continuations from
    # both shortest reference paths and prefixes already used by R1.
    # Observations drive candidate generation; the common judge is untouched.
    per_resource = {key: [e for e in tagged if resources[e] == key] for key in keys}
    pool = {}

    def add(word):
        word = word.ljust(width, ".")
        if word not in pool and word not in actor_deck:
            row = features(word)
            if row[2]:
                pool[word] = row

    for at, prefix in dict.fromkeys(entries):
        for e in tagged:
            nxt = edges[at][e]
            target = resources[e]
            if not changed(target, at, nxt):
                continue
            first = prefix + e
            # Greedy extension prioritizes transitions the R1 deck would
            # lose if we removed a slot, then fills with fresh real edges.
            for other in keys:
                if other == target:
                    continue
                for op in per_resource[other]:
                    dest = edges[nxt][op]
                    if not changed(other, nxt, dest):
                        continue
                    second = first + op
                    add(second)
                    if len(second) < width:
                        for follow in per_resource[target]:
                            add(second + follow)
                    word, seen = second, set()
                    while len(word) < width:
                        event = min(events, key=lambda event: (
                            (dest, event) in seen,
                            not bool(reference & bit_maps[0].get((dest, event), 0))))
                        seen.add((dest, event))
                        word += event
                        dest = edges[dest][event]
                    add(word)

    result, rows = list(actor_deck), list(actor_rows)
    remaining = set(range(len(result)))
    for _ in range(planner.MAX_REPLACEMENTS):
        best, high = None, rank(fold(rows))
        for slot in sorted(remaining):
            other = fold(row for i, row in enumerate(rows) if i != slot)
            needed = reference & ~other[0]
            for word, row in pool.items():
                if word in result or needed & ~row[0]:
                    continue
                score = rank(tuple(a | b for a, b in zip(other, row)))
                if score > high:
                    best, high = (slot, word, row), score
        if best is None:
            break
        slot, result_word, row = best
        result[slot], rows[slot] = result_word, row
        remaining.remove(slot)
    return result


def plan_task(task, seed):
    """Repack up to four slots, preserving R1 and Bathin's real-edge coverage."""
    padded = planner._padding(task)
    actor = planner.plan_task(padded, seed)
    deck = _scheduler(padded, seed, actor)
    return deck if "." in task["alphabet"] else [word.replace(".", "") for word in deck]

"""Actor-aware functional test scheduling; no fixture or implementation inputs."""

from collections import deque
from random import Random

from goetia import bathin

MAX_REPLACEMENTS = 4


def _padding(task):
    """Bathin expects the identity symbol; add it without changing the board."""
    if "." in task["alphabet"]:
        return task
    model = task["model"]
    edges = {state: {**row, ".": state} for state, row in model["edges"].items()}
    return {**task, "alphabet": "." + "".join(task["alphabet"]),
            "model": {**model, "edges": edges}}


def _shortest(model, events, limit):
    start, edges = model["start"], model["edges"]
    paths = {start: ""}
    queue = deque([start])
    while queue:
        state = queue.popleft()
        prefix = paths[state]
        if len(prefix) >= limit:
            continue
        for event in events:
            destination = edges[state][event]
            if destination not in paths:
                paths[destination] = prefix + event
                queue.append(destination)
    return paths


def plan_task(task, seed):
    """Preserve the Python Bathin deck's real edges and add paired actor contexts.

    Action labels, when supplied, make the same-vs-cross comparison hold the
    second operation fixed; without labels it compares any actor-tagged events.
    Identity padding may be relocated, but each trace still fits Bathin's budget.
    """
    original = task
    task = _padding(task)
    incumbent = bathin.plan_task(task, seed, engine="python")
    actors = task.get("actors") or {}
    actions = task.get("actions") or {}
    events = list(dict.fromkeys(e for e in task["alphabet"] if e != "."))
    actor_events = [e for e in events if actors.get(e) is not None]
    preserve_padding = "." in original["alphabet"]

    def output(deck):
        return list(deck) if preserve_padding else [word.replace(".", "") for word in deck]

    if len({actors[event] for event in actor_events}) < 2:
        return output(incumbent)
    Random(seed).shuffle(events)
    model = task["model"]
    start, edges, observe = model["start"], model["edges"], model["observe"]
    width = bathin.WIDTH
    ids, edge_ids = {}, {}

    def features(word):
        state, anchor = start, None
        mask = same = cross = same_changed = same_stable = cross_changed = cross_stable = 0
        for event in word:
            destination = edges[state][event]
            if event != ".":
                mask |= edge_ids.setdefault((state, event), 1 << len(edge_ids))
                if anchor and event in actors:
                    previous_state, previous_event = anchor
                    key = previous_state, previous_event, actions.get(event, "*")
                    bit = ids.setdefault(key, 1 << len(ids))
                    changed = observe[destination] != observe[state]
                    if actors[event] == actors[previous_event]:
                        same |= bit
                        if changed:
                            same_changed |= bit
                        else:
                            same_stable |= bit
                    else:
                        cross |= bit
                        if changed:
                            cross_changed |= bit
                        else:
                            cross_stable |= bit
                anchor = (state, event) if event in actors else None
            state = destination
        return mask, same, cross, same_changed, same_stable, cross_changed, cross_stable

    def fold(rows):
        result = (0,) * 7
        for row in rows:
            result = tuple(a | b for a, b in zip(result, row))
        return result

    def rank(row):
        mask, same, cross, same_changed, same_stable, cross_changed, cross_stable = row
        contrasted = (same_changed & cross_stable) | (same_stable & cross_changed)
        return ((contrasted.bit_count() * 4 + (same & cross).bit_count() * 2
                + (same | cross).bit_count()), mask.bit_count())

    original_rows = [features(word) for word in incumbent]
    reference_edges = fold(original_rows)[0]
    pool = {}

    def add(word):
        word = word.ljust(width, ".")
        if word not in pool:
            pool[word] = features(word)

    def planning_prefixes():
        # Include shortest ways in and the states reached in longer incumbent
        # routes; identical state and prefix only need one evaluation.
        yield from _shortest(model, events, width - 2).items()
        for word in incumbent:
            state, prefix = start, ""
            for event in word:
                if event == ".":
                    continue
                if len(prefix) <= width - 2:
                    yield state, prefix
                prefix += event
                state = edges[state][event]

    for state, prefix in dict.fromkeys(planning_prefixes()):
        for first in actor_events:
            groups = {}
            for follow in actor_events:
                groups.setdefault(actions.get(follow, "*"), []).append(follow)
            for group in groups.values():
                if not any(actors[e] == actors[first] for e in group) or not any(
                        actors[e] != actors[first] for e in group):
                    continue
                for follow in group:
                    branch = prefix + first + follow
                    add(branch)
                    # Greedily extend the contrast through fresh real edges.
                    at = edges[edges[state][first]][follow]
                    seen = set()
                    for i in range(len(branch), width):
                        event = min(events, key=lambda e: ((at, e) in seen,
                                    bool(reference_edges & edge_ids.get((at, e), 0))))
                        seen.add((at, event))
                        branch += event
                        at = edges[at][event]
                    add(branch)

    deck, rows = list(incumbent), list(original_rows)
    remaining = set(range(len(deck)))
    for _ in range(MAX_REPLACEMENTS):
        best = None
        best_rank = rank(fold(rows))
        for slot in sorted(remaining):
            other = fold(row for i, row in enumerate(rows) if i != slot)
            required = reference_edges & ~other[0]
            for word, row in pool.items():
                if word in deck or required & ~row[0]:
                    continue
                priority = rank(tuple(a | b for a, b in zip(other, row)))
                if priority > best_rank:
                    best_rank = priority
                    best = slot, word, row
        if best is None:
            break
        slot, deck_word, row = best
        deck[slot], rows[slot] = deck_word, row
        remaining.remove(slot)
    return output(deck)


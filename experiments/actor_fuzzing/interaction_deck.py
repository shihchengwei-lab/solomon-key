"""Normalized cross-object interaction probes for finite functional QA."""

from collections import defaultdict
from functools import lru_cache
from random import Random

from goetia import bathin

from . import planner


def witnesses(model, events, limit=5):
    """Small deterministic beam over all aliases of each visible state."""
    edges, observe = model["edges"], model["observe"]
    result = {}
    dead, hit = object(), object()
    for state in edges:
        alternatives = tuple(s for s in edges if s != state and observe[s] == observe[state])
        if not alternatives:
            result[state] = {}
            continue
        current = [(state, alternatives, "")]
        cuts = {}
        for _ in range(limit):
            expanded = {}
            for at, positions, prefix in current:
                for e in events:
                    after = edges[at][e]
                    advanced = []
                    for pos in positions:
                        if pos is dead or pos is hit:
                            advanced.append(pos)
                        else:
                            other = edges[pos][e]
                            advanced.append(hit if observe[after] != observe[other] else
                                            (dead if after == other else other))
                    vector = tuple(advanced)
                    word = prefix + e
                    expanded.setdefault((after, vector), (after, vector, word))
                    covered = tuple(s for s, pos in zip(alternatives, vector) if pos is hit)
                    if covered:
                        cuts.setdefault(covered, word)
            def priority(node):
                _, vector, _ = node
                return (sum(x is hit for x in vector), sum(x is not dead for x in vector))
            current = sorted(expanded.values(), key=priority, reverse=True)[:10]
        result[state] = {word: covered for covered, word in cuts.items()}
    return result


def plan_task(task, seed):
    padded = planner._padding(task)
    model = padded["model"]
    edges, obs, start = model["edges"], model["observe"], model["start"]
    targets = padded.get("resources") or {}
    projection = padded.get("resource_observations") or {}
    actors, actions = padded.get("actors") or {}, padded.get("actions") or {}
    events = list(dict.fromkeys(e for e in padded["alphabet"] if e != "."))
    Random(seed).shuffle(events)
    width = bathin.WIDTH
    per_target = defaultdict(list)
    for e in events:
        if targets.get(e) is not None:
            per_target[targets[e]].append(e)

    def output(deck):
        return deck if "." in task["alphabet"] else [word.replace(".", "") for word in deck]

    if len(per_target) < 2:
        return output(planner.plan_task(padded, seed))
    suffixes = witnesses(model, events, limit=4)
    bits = ({}, {}, {})

    def bit(index, key):
        table = bits[index]
        return table.setdefault(key, 1 << len(table))

    @lru_cache(maxsize=60000)
    def continuations(at, tail):
        others = {alt: alt for alt in edges if alt != at and obs[alt] == obs[at]}
        count = 0
        for e in tail:
            at = edges[at][e]
            for alt, old in tuple(others.items()):
                nxt = edges[old][e]
                if obs[nxt] != obs[at]:
                    count += 1
                    del others[alt]
                elif nxt == at:
                    del others[alt]
                else:
                    others[alt] = nxt
            if not others:
                break
        return count > 0

    @lru_cache(maxsize=60000)
    def features(word):
        word = word.replace(".", "")
        at, used, covered, reading = start, 0, 0, 0
        prepared = {}
        for index, e in enumerate(word):
            nxt = edges[at][e]
            used |= bit(0, (at, e))
            target = targets.get(e)
            scoped = projection.get(target)
            if target is not None:
                if scoped:
                    focused = scoped[at] != scoped[start]
                    changed = scoped[nxt] != scoped[at]
                else:
                    focused = target in prepared
                    changed = nxt != at
                peers = []
                for peer in per_target:
                    if peer == target:
                        continue
                    local = projection.get(peer)
                    ready = local[at] != local[start] if local else peer in prepared
                    if ready:
                        peers.append((peer, local))
                for peer, local in peers:
                    peer_changes = local[nxt] != local[at] if local else None
                    # Actor identity is reduced to same/other when we can
                    # compare it with the preparation, avoiding name counts.
                    prior = prepared.get(peer)
                    relation = actors.get(e) == prior[1] if prior is not None else None
                    interaction = (target, peer, actions.get(e, e), focused,
                                   changed, peer_changes, prior[0] if prior else None, relation)
                    covered |= bit(1, interaction)
                    tail = word[index + 1:index + 5]
                    if (continuations(nxt, tail) or
                            any(targets.get(follow) == peer for follow in tail)):
                        reading |= bit(2, interaction)
                if changed:
                    prepared[target] = (actions.get(e, e), actors.get(e))
            at = nxt
        return used, covered, reading

    paths = planner._shortest(model, events, width - 2)
    entries = list(paths.items())
    # Preserve a bounded variety of local preparation histories by tracking
    # tagged effective operations in addition to the reference state.
    frontier = [(start, "", frozenset())]
    for _ in range(min(6, width - 3)):
        expanded = defaultdict(list)
        for at, prefix, active in frontier:
            for e in events:
                nxt = edges[at][e]
                if nxt == at:
                    continue
                target = targets.get(e)
                work = active | {target} if target is not None else active
                choices = expanded[nxt]
                if len(choices) < 3 and all(work != previous[2] for previous in choices):
                    choices.append((nxt, prefix + e, work))
        frontier = [row for group in expanded.values() for row in group]
        entries.extend((at, prefix) for at, prefix, active in frontier if len(active) >= 2)

    pool = {}
    def add(word):
        if word and len(word) <= width:
            word = word.ljust(width, ".")
            if word not in pool:
                pool[word] = features(word)

    for at, prefix in dict.fromkeys(entries):
        if len(prefix) >= width:
            continue
        for event in events:
            target = targets.get(event)
            nxt = edges[at][event]
            word = prefix + event
            add(word)
            # Include no-ops at the target explicitly; a later scoped operation
            # can reveal an unexpected local or peer mutation after a no-op.
            for peer, options in per_target.items():
                if peer == target:
                    continue
                for follow in options:
                    add(word + follow)
            for tail in list(suffixes[nxt])[:4]:
                add(word + tail)

    # Individually valuable short probes can be extended without a reset.
    # Reserve most budget for different contrast types, not raw aliases.
    promising = sorted(pool, key=lambda w: (
        pool[w][2].bit_count(), pool[w][1].bit_count(), pool[w][0].bit_count()),
        reverse=True)[:300]
    for probe in promising:
        word = probe.rstrip(".")
        for _ in range(width - len(word)):
            options = [(word + e, features(word + e)) for e in events]
            word, _ = max(options, key=lambda item: (
                4 * item[1][1].bit_count() + 3 * item[1][2].bit_count(),
                item[1][0].bit_count()))
            add(word)

    seen, result = (0, 0, 0), []
    remain = dict(pool)
    for _ in range(bathin.SLOTS):
        if not remain:
            remain = dict(pool)
        def score(word):
            a, b, c = tuple(x & ~y for x, y in zip(remain[word], seen))
            return (3 * b.bit_count() + 5 * c.bit_count() + a.bit_count(),
                    b.bit_count(), c.bit_count())
        winner = max(remain, key=score)
        seen = tuple(x | y for x, y in zip(remain.pop(winner), seen))
        result.append(winner)
    return output(result)

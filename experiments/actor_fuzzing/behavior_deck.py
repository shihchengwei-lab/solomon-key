"""Preserve behavior contrasts while packing coverage for finite contracts."""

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


def _pack(task, seed):
    padded = planner._padding(task)
    incumbent = planner.plan_task(padded, seed)
    model = padded["model"]
    start, edges = model["start"], model["edges"]
    events = list(dict.fromkeys(e for e in padded["alphabet"] if e != "."))
    Random(seed).shuffle(events)
    suffixes = witnesses(model, events)
    width = bathin.WIDTH

    def output(deck):
        return deck if "." in task["alphabet"] else [word.replace(".", "") for word in deck]


    if not events:
        return output(incumbent), (0,) * 4, (0,) * 4

    by_state = suffixes

    @lru_cache(maxsize=30000)
    def detected(at, tail):
        pending = {s: s for s in edges if s != at and model["observe"][s] == model["observe"][at]}
        hits = []
        for e in tail:
            at = edges[at][e]
            for original, pos in tuple(pending.items()):
                other = edges[pos][e]
                if model["observe"][at] != model["observe"][other]:
                    hits.append(original)
                    pending.pop(original)
                elif other == at:
                    pending.pop(original)
                else:
                    pending[original] = other
            if not pending:
                break
        return hits

    resource = padded.get("resources") or {}
    actions = padded.get("actions") or {}
    projections = padded.get("resource_observations") or {}
    bits = ({}, {}, {}, {})
    def bit(index, key):
        table = bits[index]
        return table.setdefault(key, 1 << len(table))

    @lru_cache(maxsize=80_000)
    def features(padded_word):
        word = padded_word.replace(".", "")
        walked = distinguish = transition = scoped = 0
        prepared = {}
        at = start
        for i, e in enumerate(word):
            walked |= bit(0, (at, e))
            nxt = edges[at][e]
            for alt in detected(nxt, word[i + 1:i + 6]):
                distinguish |= bit(1, (at, e, alt))
                if alt == at:
                    transition |= bit(2, (at, e))
            target = resource.get(e)
            if target is not None:
                proj = projections.get(target)
                changed = proj[at] != proj[nxt] if proj else at != nxt
                if changed:
                    action = actions.get(e, e)
                    local = (repr(proj[at]), repr(proj[nxt])) if proj else ()
                    for other, other_proj in projections.items():
                        if other == target or other_proj[at] == other_proj[start]:
                            continue
                        if other_proj[at] == other_proj[nxt]:
                            scoped |= bit(3, (target, other, action, local, repr(other_proj[at])))
                    if not projections:
                        # Metadata-only context contrast, not a claim that the
                        # untouched resource was mechanically observed.
                        for other, prep in prepared.items():
                            if other != target:
                                scoped |= bit(3, (target, other, action, prep))
                    prepared[target] = action
            at = nxt
        return walked, distinguish, transition, scoped

    paths = planner._shortest(model, events, width - 1)
    entries = list(paths.items())
    deep_edges = 0
    for state, prefix in paths.items():
        simultaneous = sum(projection[state] != projection[start]
                           for projection in projections.values())
        # When the contract does not declare resource projections, this is
        # merely a structural depth proxy, not an asserted domain property.
        prepared = simultaneous >= 2 if projections else len(prefix) >= 2
        if prepared:
            for e in events:
                deep_edges |= bit(0, (state, e))
        if len(prefix) <= width - 2:
            entries.extend((edges[state][e], prefix + e) for e in events)

    # Bounded alternative paths retain different real-edge histories.
    front = [(start, "", frozenset())]
    for _ in range(min(width - 3, 6)):
        frontier = {}
        for at, prefix, seen in front:
            for e in events:
                nxt = edges[at][e]
                edge = bit(0, (at, e))
                if edge in seen:
                    continue
                routes = frontier.setdefault(nxt, [])
                history = seen | {edge}
                if len(routes) < 3 and all(history != r[2] for r in routes):
                    routes.append((nxt, prefix + e, history))
        front = [r for routes in frontier.values() for r in routes]
        entries.extend((at, prefix) for at, prefix, _ in front)

    pool = {word: features(word) for word in incumbent}
    def record(word):
        if 0 < len(word) <= width:
            word = word.ljust(width, ".")
            if word not in pool:
                pool[word] = features(word)

    for at, prefix in dict.fromkeys(entries):
        if len(prefix) >= width:
            continue
        for e in events:
            nxt = edges[at][e]
            for tail in ("", *by_state[nxt]):
                word = prefix + e + tail
                if len(word) > width:
                    continue
                record(word)
                state, visited = start, set()
                for char in word:
                    visited.add((state, char))
                    state = edges[state][char]
                while len(word) < width:
                    add = min(events, key=lambda c: (
                        (state, c) in visited,
                        not bool(deep_edges & bits[0].get((state, c), 0))))
                    visited.add((state, add))
                    state = edges[state][add]
                    word += add
                record(word)

    def fold(rows):
        acc = (0,) * 4
        for row in rows:
            acc = tuple(a | b for a, b in zip(acc, row))
        return acc

    baseline = fold(pool[w] for w in incumbent)

    def feasible(row):
        # The mandatory units are diagnostic contrasts, not raw reference edges
        # or a fixed subset of incumbent routes.
        return all(not (old & ~new) for old, new in zip(baseline[1:], row[1:]))

    def rank(row):
        edges, latent, stale, scoped = row
        return (4 * latent.bit_count() + 2 * stale.bit_count()
                + 5 * scoped.bit_count(), edges.bit_count())

    # Start with a feasible deck and repack every slot that can be improved
    # while preserving all contrasts R1 actually exercised. No swap cap.
    deck = list(incumbent)
    rows = [pool[word] for word in deck]
    for _ in range(bathin.SLOTS):
        best, best_rank = None, rank(fold(rows))
        for slot in range(len(deck)):
            other = fold(row for i, row in enumerate(rows) if i != slot)
            required = tuple(old & ~present for old, present in zip(baseline[1:], other[1:]))
            for word, row in pool.items():
                if word in deck or any(x & ~y for x, y in zip(required, row[1:])):
                    continue
                priority = rank(tuple(a | b for a, b in zip(other, row)))
                if priority > best_rank:
                    best, best_rank = (slot, word, row), priority
        if best is None:
            break
        slot, word, row = best
        deck[slot], rows[slot] = word, row
    assert feasible(fold(rows))
    return output(deck), baseline, fold(rows)


def plan_task(task, seed):
    return _pack(task, seed)[0]

"""Build a fresh coverage and continuation deck for finite functional contracts."""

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
        return output(planner.plan_task(padded, seed))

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

    bits = ({}, {}, {})
    def bit(index, key):
        table = bits[index]
        return table.setdefault(key, 1 << len(table))

    @lru_cache(maxsize=80_000)
    def features(padded_word):
        word = padded_word.replace(".", "")
        walked = distinguish = transition = 0
        at = start
        for i, e in enumerate(word):
            walked |= bit(0, (at, e))
            nxt = edges[at][e]
            for alt in detected(nxt, word[i + 1:i + 6]):
                distinguish |= bit(1, (at, e, alt))
                if alt == at:
                    transition |= bit(2, (at, e))
            at = nxt
        return walked, distinguish, transition

    projections = padded.get("resource_observations") or {}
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

    r1 = set(incumbent)
    elite = sorted(r1, key=lambda word: (
        -(pool[word][0] & deep_edges).bit_count(), -pool[word][1].bit_count(), word))

    def pack(weights, keep):
        retain = elite[:keep]
        remain = {word: row for word, row in pool.items() if word not in retain}
        seen = (0, 0, 0)
        for word in retain:
            seen = tuple(a | b for a, b in zip(seen, pool[word]))
        deck = list(retain)
        for _ in range(bathin.SLOTS - len(retain)):
            if not remain:
                remain = dict(pool)
            def score(word):
                ea, eb, ec = remain[word]
                a, b, c = seen
                new = ea & ~a
                return (weights[0] * new.bit_count()
                        + weights[1] * (new & deep_edges).bit_count()
                        + weights[2] * (eb & ~b).bit_count()
                        + weights[3] * (ec & ~c).bit_count(), word in r1)
            winner = max(remain, key=score)
            seen = tuple(a | b for a, b in zip(seen, remain.pop(winner)))
            deck.append(winner)
        a, b, c = seen
        return ((4 * a.bit_count() + 3 * (a & deep_edges).bit_count()
                 + 3 * b.bit_count() + c.bit_count(), sum(w in r1 for w in deck)), deck)

    packs = [pack(weights, keep) for weights, keep in (
        ((5, 4, 2, 1), 4), ((3, 3, 6, 2), 3), ((4, 7, 3, 1), 5))]
    return output(max(packs, key=lambda bundle: bundle[0])[1])

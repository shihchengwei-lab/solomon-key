"""Transition-conditioned suffix scheduling for observable finite-state contracts."""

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

    if not any(suffixes.values()):
        return output(incumbent)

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

    def fold(rows):
        x = y = z = 0
        for a, b, c in rows:
            x |= a
            y |= b
            z |= c
        return x, y, z

    def rank(masks):
        edges_mask, distinct, transition = masks
        return (distinct.bit_count() + 2 * transition.bit_count(), edges_mask.bit_count())

    incumbent_rows = [features(word) for word in incumbent]
    reference = fold(incumbent_rows)[0]
    prefixes = list(planner._shortest(model, events, width - 2).items())
    for word in incumbent:
        at, prefix = start, ""
        for e in word.replace(".", ""):
            if len(prefix) <= width - 2:
                prefixes.append((at, prefix))
            at = edges[at][e]
            prefix += e

    pool = {}
    for at, prefix in dict.fromkeys(prefixes):
        for e in events:
            nxt = edges[at][e]
            for witness in by_state[nxt]:
                word = prefix + e + witness
                if len(word) > width:
                    continue
                padded_word = word.ljust(width, ".")
                if padded_word not in pool:
                    pool[padded_word] = features(padded_word)
                # One extended candidate helps replace a partially redundant
                # incumbent route without discarding its unique real edges.
                at_end, seen = start, set()
                for char in word:
                    seen.add((at_end, char))
                    at_end = edges[at_end][char]
                while len(word) < width:
                    pick = min(events, key=lambda event: (
                        (at_end, event) in seen,
                        not bool(reference & bits[0].get((at_end, event), 0))))
                    seen.add((at_end, pick))
                    at_end = edges[at_end][pick]
                    word += pick
                if word not in pool:
                    pool[word] = features(word)

    deck, rows = list(incumbent), list(incumbent_rows)
    remaining = set(range(len(deck)))
    for _ in range(planner.MAX_REPLACEMENTS):
        best, high = None, rank(fold(rows))
        for slot in sorted(remaining):
            other = fold(row for i, row in enumerate(rows) if slot != i)
            required = reference & ~other[0]
            for word, row in pool.items():
                if word in deck or required & ~row[0]:
                    continue
                score = rank(tuple(a | b for a, b in zip(other, row)))
                if score > high:
                    best, high = (slot, word, row), score
        if best is None:
            break
        slot, word, row = best
        deck[slot], rows[slot] = word, row
        remaining.remove(slot)
    return output(deck)

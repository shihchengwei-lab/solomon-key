"""Counterfactual suffix scheduling for observable finite-state contracts."""

from collections import defaultdict, deque
from functools import lru_cache
from random import Random

from goetia import bathin

from . import planner


def witnesses(model, events, limit=4):
    """Shortest words separating equal-observation states in the public model."""
    edges, observe = model["edges"], model["observe"]
    states = tuple(edges)
    result = {state: {} for state in states}
    for i, left in enumerate(states):
        for right in states[i + 1:]:
            if observe[left] != observe[right]:
                continue
            queue = deque([(left, right, "")])
            seen = {(left, right)}
            while queue:
                a, b, prefix = queue.popleft()
                if len(prefix) == limit:
                    continue
                found = None
                for e in events:
                    aa, bb = edges[a][e], edges[b][e]
                    word = prefix + e
                    if observe[aa] != observe[bb]:
                        found = word
                        break
                    if aa != bb and (aa, bb) not in seen:
                        seen.add((aa, bb))
                        queue.append((aa, bb, word))
                if found is not None:
                    result[left][right] = result[right][left] = found
                    break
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

    by_state = {}
    for at, alternates in suffixes.items():
        groups = defaultdict(list)
        for alternate, suffix in alternates.items():
            groups[suffix].append(alternate)
        by_state[at] = groups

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
            for length in range(1, min(4, len(word) - i - 1) + 1):
                for alt in by_state[nxt].get(word[i + 1:i + 1 + length], ()):
                    distinguish |= bit(1, (nxt, alt))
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
        return (distinct.bit_count() + 5 * transition.bit_count(), edges_mask.bit_count())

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

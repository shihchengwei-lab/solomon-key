"""Experimental Furcas planner: look for facts an event must leave unchanged."""

import json
from collections import defaultdict, deque
from itertools import combinations
from random import Random

from goetia import bathin

PROBES = 4


def _fields(value):
    """Interpret JSON arrays/maps as fields; an opaque observation is one field."""
    if isinstance(value, str):
        try:
            decoded = json.loads(value)
            if isinstance(decoded, (list, dict)):
                value = decoded
        except (ValueError, TypeError):
            pass
    if isinstance(value, dict):
        return value
    if isinstance(value, (list, tuple)):
        return dict(enumerate(value))
    return {0: value}


def _pairs(edges, state, word):
    for event in word:
        yield state, event
        state = edges[state][event]


def _shortest(edges, state, events, limit):
    paths = {state: ""}
    queue = deque([state])
    while queue:
        here = queue.popleft()
        word = paths[here]
        if len(word) == limit:
            continue
        for event in events:
            nxt = edges[here][event]
            if nxt not in paths:
                paths[nxt] = word + event
                queue.append(nxt)
    return paths


def _obligations(edges, observe, events, paths):
    """A field is interesting only if that event changes it in some context."""
    fields = {s: _fields(observe[s]) for s in observe}
    changes = {}
    can_change = defaultdict(set)
    for state in paths:
        for event in events:
            before, after = fields[state], fields[edges[state][event]]
            missing = object()
            shared = before.keys() & after.keys()
            changed = {k for k in before.keys() | after.keys()
                       if before.get(k, missing) != after.get(k, missing)}
            can_change[event].update(changed)
            changes[state, event] = shared - changed, bool(changed)
    weights = {}
    for (state, event), (stable, changed) in changes.items():
        for field in stable & can_change[event]:
            # Blocked actions and partial updates are different test obligations.
            weights[state, event, field] = 2 if not changed else 1
    return weights




def plan_task(task, seed):
    """Losslessly repack up to four traces, individually or in pairs."""
    incumbent = bathin.plan_task(task, seed, engine="python")
    model = task["model"]
    start, edges, observe = model["start"], model["edges"], model["observe"]
    events = list(dict.fromkeys(e for e in task["alphabet"] if e != "."))
    if not events:
        return incumbent
    Random(seed).shuffle(events)
    width = bathin.WIDTH
    padding = "." if "." in task["alphabet"] else events[0]
    reachable = _shortest(edges, start, events, width)
    obligations = _obligations(edges, observe, events, reachable)

    # A bit per reference edge and extra bits for distinct test obligations.
    edge_ids = {}
    scores = defaultdict(lambda: 1)
    for (state, event, _), weight in obligations.items():
        scores[state, event] += weight
    for state, prefix in reachable.items():
        if len(prefix) < width:
            for event in events:
                scores[state, event] += min(4, len(prefix) // 2)

    def masks(word):
        pairs = score = 0
        for pair in _pairs(edges, start, word):
            if pair not in edge_ids:
                offset = sum(item[2] for item in edge_ids.values())
                size = scores[pair]
                edge_ids[pair] = (1 << len(edge_ids), ((1 << size) - 1) << offset, size)
            edge, weight, _ = edge_ids[pair]
            pairs |= edge
            score |= weight
        return pairs, score

    def combine(rows):
        cover = value = 0
        for mask, weight in rows:
            cover |= mask
            value |= weight
        return cover, value

    raw = [masks(word) for word in incumbent]
    base, _ = combine(raw)
    def fill(prefix, offset=0):
        word, current = prefix, start
        for event in prefix:
            current = edges[current][event]
        seen = set(_pairs(edges, start, word))
        ordered = events[offset:] + events[:offset]
        while len(word) < width:
            paths = _shortest(edges, current, ordered, width - len(word) - 1)
            pick, best = None, 0
            for state, route in paths.items():
                for event in ordered:
                    pair = state, event
                    if pair in seen or (pair in edge_ids and base & edge_ids[pair][0]):
                        continue
                    rank = scores[pair] / (len(route) + 1)
                    if rank > best:
                        pick, best = (route, state, event), rank
            if pick is None:
                break
            route, state, event = pick
            word += route + event
            current = edges[state][event]
            seen.update(_pairs(edges, start, word))
        return word.ljust(width, padding)

    pool = {}
    def add(word):
        if word not in pool:
            pool[word] = masks(word)

    for word in incumbent:
        add(word)
        for i in range(width):
            for event in events:
                # Preserve everything through the common prefix, then branch.
                branch = word[:i] + event
                add(branch + word[i + 1:])
                add(fill(branch))

    for state, prefix in reachable.items():
        if len(prefix) >= width:
            continue
        for event in events:
            if scores[state, event] <= 1:
                continue
            word = prefix + event
            add(word.ljust(width, padding))
            add(fill(word))

    result = list(incumbent)
    remaining = set(range(len(incumbent)))
    left = PROBES
    while left:
        current = [pool[word] for word in result]
        _, old_value = combine(current)
        best = None
        rank = (0, 0)
        for n in range(1, min(2, left) + 1):
            for slots in combinations(sorted(remaining), n):
                other, other_value = combine(row for i, row in enumerate(current) if i not in slots)
                required = base & ~other
                step_pool = [(word, edges_ & required, value & ~other_value)
                             for word, (edges_, value) in pool.items()
                             if word not in result or word in {result[i] for i in slots}]
                step_pool.sort(key=lambda row: (row[1].bit_count(), row[2].bit_count()), reverse=True)
                if n == 1:
                    options = ((a[0:1], a[1], a[2]) for a in step_pool if a[1] == required)
                else:
                    # Bound search while retaining choices that can carry more
                    # unique baseline edges and complementary novel coverage.
                    pool2 = step_pool[:36]
                    for i in slots:
                        word = result[i]
                        candidate = (word, pool[word][0] & required, pool[word][1] & ~other_value)
                        if candidate not in pool2:
                            pool2.append(candidate)
                    options = (((a[0], b[0]), a[1] | b[1], a[2] | b[2])
                               for a, b in combinations(pool2, 2) if a[1] | b[1] == required)
                for words, _, coverage in options:
                    potential = other_value | coverage
                    net = potential.bit_count() - old_value.bit_count()
                    if (net, -n) > rank:
                        rank, best = (net, -n), (slots, words)
        if best is None:
            break
        slots, words = best
        for slot, word in zip(slots, words):
            result[slot] = word
            remaining.remove(slot)
        left -= len(slots)
    return result


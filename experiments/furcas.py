"""Experimental Furcas planner: look for facts an event must leave unchanged."""

import json
from collections import defaultdict, deque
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
    """Replace up to four traces without losing any incumbent reference edge."""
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
    if not obligations:
        return incumbent
    weights = defaultdict(int)
    for (state, event, _), weight in obligations.items():
        weights[state, event] += weight

    def cover(word):
        return frozenset(_pairs(edges, start, word))

    def value(pairs):
        return sum(weights.get(pair, 0) for pair in pairs)

    def fill(prefix, known):
        word = prefix
        current = start
        for event in word:
            current = edges[current][event]
        seen = set(known) | cover(word)
        while len(word) < width:
            paths = _shortest(edges, current, events, width - len(word) - 1)
            pick, best = None, 0
            for state, route in paths.items():
                for event in events:
                    pair = (state, event)
                    rank = weights.get(pair, 0) / (len(route) + 1)
                    if pair not in seen and rank > best:
                        pick, best = (route, state, event), rank
            if pick is None:
                break
            route, state, event = pick
            word += route + event
            current = edges[state][event]
            seen.update(cover(word))
        return word.ljust(width, padding)

    result = list(incumbent)
    base_edges = set().union(*(cover(word) for word in incumbent))
    remaining = set(range(len(incumbent)))
    pool = {}
    for state, prefix in reachable.items():
        if len(prefix) >= width:
            continue
        for event in events:
            if (state, event) in weights:
                word = prefix + event
                candidate = word.ljust(width, padding)
                pool[candidate] = cover(candidate)
                extended = fill(word, base_edges)
                pool[extended] = cover(extended)

    for _ in range(PROBES):
        covered = [cover(word) for word in result]
        all_edges = set().union(*covered)
        best_rank, best = (0, 0, 0), None
        for slot in sorted(remaining):
            other = set().union(*(v for i, v in enumerate(covered) if i != slot))
            required = base_edges - other
            # Alter a tail, not a unique prefix. Trying every prefix allows an
            # idle stretch or a no-progress suffix to make room for a probe.
            source = result[slot]
            extensions = dict(pool)
            for offset in range(width - 1, -1, -1):
                candidate = fill(source[:offset], other | required)
                extensions[candidate] = cover(candidate)
            for candidate, candidate_edges in extensions.items():
                if candidate in result or not required <= candidate_edges:
                    continue
                gained = candidate_edges - all_edges
                lost = all_edges - (other | candidate_edges)
                rank = (value(gained) - value(lost), len(gained) - len(lost),
                        sum(a == b for a, b in zip(source, candidate)))
                if rank[0] > 0 and rank > best_rank:
                    best_rank, best = rank, (slot, candidate)
        if best is None:
            break
        slot, candidate = best
        result[slot] = candidate
        remaining.remove(slot)
    return result


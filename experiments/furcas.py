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
    """Produce an equal-sized deck from a Python Bathin baseline and four probes."""
    incumbent = bathin.plan_task(task, seed, engine="python")
    model = task["model"]
    start, edges, observe = model["start"], model["edges"], model["observe"]
    events = list(dict.fromkeys(e for e in task["alphabet"] if e != "."))
    if not events:
        return incumbent
    Random(seed).shuffle(events)
    width = bathin.WIDTH
    reachable = _shortest(edges, start, events, width)
    obligations = _obligations(edges, observe, events, reachable)
    if not obligations:
        return incumbent

    by_pair = defaultdict(set)
    for obligation in obligations:
        by_pair[obligation[:2]].add(obligation)

    def covered(word):
        return set().union(*(by_pair[p] for p in _pairs(edges, start, word)))

    features = [covered(word) for word in incumbent]
    all_features = set().union(*features)
    def retained_score(removed):
        retained = set().union(*(f for i, f in enumerate(features) if i not in removed))
        return sum(obligations[k] for k in retained), retained

    # Preserve the ten incumbent traces covering the most existing obligations.
    drop, lost = max(((drop, retained_score(drop)) for drop in
                      combinations(range(len(incumbent)), PROBES)),
                     key=lambda item: item[1][0])
    known = lost[1]
    targets = set(by_pair)
    result = list(incumbent)
    used = set(result)

    def route(missing):
        word, current = "", start
        while len(word) < width and missing:
            room = width - len(word)
            paths = _shortest(edges, current, events, room - 1)
            choices = ((state, event, prefix) for state, prefix in paths.items()
                       for event in events if (state, event) in targets)
            best, choice = 0, None
            for state, event, prefix in choices:
                focus = by_pair[state, event] & missing
                score = sum(obligations[k] for k in focus) / (len(prefix) + 1)
                if score > best:
                    best, choice = score, (state, event, prefix)
            if choice is None:
                break
            state, event, prefix = choice
            word += prefix + event
            current = edges[state][event]
            missing -= covered(word)
        # The board's '.' is intentionally idle; use a real event if absent.
        return word.ljust(width, "." if "." in task["alphabet"] else events[0])

    for slot in drop:
        # First restore incumbent facts that would otherwise be dropped, then
        # explore fresh facts where the event's behavior depends on history.
        pool = [route(set(obligations) - known), route(all_features - known)]
        for state, prefix in reachable.items():
            if len(prefix) == width:
                continue
            for event in events:
                if by_pair[state, event] - known:
                    pool.append((prefix + event).ljust(width, "." if "." in task["alphabet"] else events[0]))
        own = incumbent[slot]
        pick, hit = max(((w, covered(w)) for w in [own, *pool] if w == own or w not in used),
                        key=lambda item: (len((item[1] & all_features) - known),
                                          sum(obligations[k] for k in item[1] - known)))
        result[slot] = pick
        used.add(pick)
        known.update(hit)
    return result


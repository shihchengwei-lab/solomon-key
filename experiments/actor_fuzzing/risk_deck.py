"""Prioritize public behavioral risk and diverse concrete reference transitions."""
from collections import defaultdict
from functools import lru_cache

from goetia import bathin
from . import calibrated_deck, planner, suffix_deck


def plan_task(task, seed):
    padded = planner._padding(task)
    base = planner.plan_task(padded, seed)
    resources = task.get("resources") or {}
    projections = task.get("resource_observations") or {}
    if len(projections) < 2:
        return base if "." in task["alphabet"] else [w.replace(".", "") for w in base]
    suffix = suffix_deck.plan_task(padded, seed)
    pool, baseline = calibrated_deck.prepare(padded, [base, suffix])
    model = padded["model"]
    edges, obs, start = model["edges"], model["observe"], model["start"]
    actions = task.get("actions") or {}
    events = [e for e in padded["alphabet"] if e != "."]
    peer_events = defaultdict(list)
    for e in events:
        if e in resources:
            peer_events[resources[e]].append(e)

    @lru_cache(None)
    def posture(resource, state):
        peer = projections[resource]
        possible = tuple(sorted(actions.get(e, e) for e in peer_events[resource]
                                if edges[state][e] != state))
        return peer[state] != peer[start], possible

    @lru_cache(None)
    def priority(state, event):
        target = resources.get(event)
        if target not in projections:
            return 1
        next_state = edges[state][event]
        active, available = posture(target, state)
        peers = [posture(r, state) for r in projections if r != target]
        ready = sum(active and bool(ops) for active, ops in peers)
        projected_change = projections[target][state] != projections[target][next_state]
        shared_or_latent = state != next_state and not projected_change
        return 2 + 3 * ready + 2 * active + 2 * (next_state == state and ready > 0) + 2 * shared_or_latent

    rows = {}
    masks = {}
    position = 0
    for word, row in pool.items():
        state, bits = start, 0
        for event in word.replace(".", ""):
            key = state, event
            if key not in masks:
                weight = priority(*key)
                masks[key] = ((1 << weight) - 1) << position
                position += weight
            bits |= masks[key]
            state = edges[state][event]
        rows[word] = row + (bits,)

    incumbent_bits = 0
    for word in base:
        incumbent_bits |= rows[word][-1]
    selected, covered = [], (0,) * 5
    remaining = dict(rows)
    for _ in range(bathin.SLOTS):
        if not remaining:
            remaining = dict(rows)
        def score(word):
            gain = [a & ~b for a, b in zip(remaining[word], covered)]
            retained = (gain[-1] & incumbent_bits).bit_count()
            total = (2 * gain[-1].bit_count() + retained
                     + gain[1].bit_count() + 2 * gain[2].bit_count()
                     + 2 * gain[3].bit_count())
            return total, retained, len(word.rstrip("."))
        winner = max(remaining, key=score)
        selected.append(winner)
        covered = tuple(a | b for a, b in zip(covered, remaining.pop(winner)))
    return selected if "." in task["alphabet"] else [w.replace(".", "") for w in selected]

"""Prioritize public behavioral risk and diverse concrete reference transitions."""
from collections import defaultdict
from functools import lru_cache

from goetia import bathin
from . import calibrated_deck, planner, suffix_deck


WEIGHTS = {}


def edge_describer(task):
    model = task["model"]
    edges, obs, start = model["edges"], model["observe"], model["start"]
    resource, maps = task["resources"], task["resource_observations"]
    group = {r: [e for e in task["alphabet"] if resource.get(e) == r] for r in maps}

    @lru_cache(None)
    def signature(r, state):
        view = maps[r]
        active = view[state] != view[start]
        moves = sum(edges[state][e] != state for e in group[r])
        visible = sum(view[edges[state][e]] != view[state] for e in group[r])
        return active, min(moves, 3), min(visible, 3)

    def describe(state, event):
        r = resource.get(event)
        if r not in maps:
            return ("unscoped",)
        target = edges[state][event]
        peer = tuple(sorted(signature(other, state) for other in maps if other != r))
        local = signature(r, state)
        changed = maps[r][state] != maps[r][target]
        global_only = obs[state] != obs[target] and not changed and all(
            view[state] == view[target] for view in maps.values())
        hidden = state != target and obs[state] == obs[target]
        witnesses = min(3, sum(obs[edges[state][e]] != obs[edges[target][e]]
                               for other, events in group.items() if other != r
                               for e in events))
        return (f"local:{local}", f"peer:{peer}", f"noop:{state==target}",
                f"changed:{changed}", f"global:{global_only}", f"hidden:{hidden}",
                f"future:{witnesses}", f"joint:{local[0], any(p[0] for p in peer), state==target}",
                f"effects:{changed, global_only, hidden, witnesses}")
    return describe


def predict(features, weights=None):
    weights = WEIGHTS if weights is None else weights
    return sum(weights.get(feature, 0.0) for feature in features)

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

    describe = edge_describer(padded)

    @lru_cache(None)
    def priority(state, event):
        return max(1, min(14, round(6 + predict(describe(state, event)) * 3)))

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
# Leave-one-workflow-out pairwise AUC: [0.828, 0.799, 0.71, 0.715, 0.849, 0.791, 0.823, 0.817, 0.848, 0.718]
WEIGHTS = {'changed:False': -0.3294,
 'changed:True': 0.3598,
 'effects:(False, False, False, 0)': -0.5374,
 'effects:(False, False, True, 0)': 0.144,
 'effects:(False, False, True, 1)': 0.0463,
 'effects:(True, False, False, 3)': 0.3598,
 'future:0': -0.3425,
 'future:1': 0.0463,
 'future:3': 0.3598,
 'global:False': -0.0,
 'hidden:False': -0.0249,
 'hidden:True': 0.1372,
 'joint:(False, False, False)': -0.5308,
 'joint:(False, False, True)': -0.9739,
 'joint:(False, True, False)': -0.15,
 'joint:(False, True, True)': -1.4977,
 'joint:(True, False, False)': -1.3318,
 'joint:(True, False, True)': -1.2501,
 'joint:(True, True, False)': 0.53,
 'joint:(True, True, True)': -0.1579,
 'local:(False, 1, 1)': -0.9943,
 'local:(True, 1, 1)': 0.1747,
 'local:(True, 2, 1)': 0.0512,
 'local:(True, 2, 2)': 0.2496,
 'local:(True, 3, 1)': 0.1829,
 'local:(True, 3, 2)': 0.0881,
 'local:(True, 3, 3)': 0.4009,
 'noop:False': 0.3087,
 'noop:True': -0.5374,
 'peer:((False, 1, 1),)': -1.8018,
 'peer:((True, 1, 1),)': 0.035,
 'peer:((True, 2, 1),)': 0.1089,
 'peer:((True, 2, 2),)': 0.0998,
 'peer:((True, 3, 1),)': 0.1829,
 'peer:((True, 3, 2),)': 0.3084,
 'peer:((True, 3, 3),)': -0.0568}

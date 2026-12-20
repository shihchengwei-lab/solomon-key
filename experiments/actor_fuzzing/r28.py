"""Pairwise suffix ranker for finite reference state machines."""
from math import exp

WEIGHTS = ()


def features(task, prefix, suffix):
    m = task["model"]
    edges, obs = m["edges"], m["observe"]
    projections = task.get("resource_observations") or {}
    resources = task.get("resources") or {}
    state = m["start"]
    focus = None
    for e in prefix.replace(".", ""):
        state = edges[state][e]
        if resources.get(e) is not None:
            focus = resources[e]
    alternate = {s: s for s in edges if s != state and obs[s] == obs[state]}
    scale = max(1, len(alternate))
    seen = set()
    revealed = early = cleanup = cross_hit = 0
    changed = peer = shared = latent = 0
    for e in suffix.replace(".", ""):
        nxt = edges[state][e]
        seen.add((state, e))
        target = resources.get(e)
        cross = target is not None and focus is not None and target != focus
        if obs[state] != obs[nxt]:
            changed += 1
            peer += cross
            shared += bool(projections) and all(v[nxt] == v[state] for v in projections.values())
        elif state != nxt:
            latent += 1
        for original, bad in tuple(alternate.items()):
            new_bad = edges[bad][e]
            if obs[new_bad] != obs[nxt]:
                revealed += 1
                cross_hit += cross
                early += revealed == 1
                del alternate[original]
            elif new_bad == nxt:
                cleanup += 1
                del alternate[original]
            else:
                alternate[original] = new_bad
        state = nxt
    return (revealed / scale, cleanup / scale, cross_hit / scale, early, changed,
            peer, shared, latent, len(seen), bool(alternate))


def score(task, prefix, suffix, model=None):
    values = features(task, prefix, suffix)
    model = WEIGHTS if model is None else model
    if not model:
        return 4 * values[0] + values[2] + 0.1 * values[4]
    return sum(a*b for a,b in zip(values, model))


def fit(rows):
    """Rows: (task, prefix, suffix pool, aligned labels or dict suffix->label)."""
    groups = []
    for task, prefix, pool, labels in rows:
        if isinstance(labels, dict):
            labels = [labels[s] for s in pool]
        pos, neg = [], []
        for suffix, label in zip(pool, labels):
            (pos if label else neg).append(features(task, prefix, suffix))
        if pos and neg:
            groups.append([tuple(a-b for a,b in zip(x,y)) for x in pos for y in neg])
    if not groups:
        return ()
    weights = [0.] * len(groups[0][0])
    for i in range(65):
        gradient = [0.] * len(weights)
        for group in groups:
            for delta in group:
                logit = sum(w*d for w,d in zip(weights, delta))
                g = 1/(1+exp(max(-30,min(30,logit)))) / len(group)
                for j,d in enumerate(delta):
                    gradient[j] += g*d
        for j in range(len(weights)):
            weights[j] += (gradient[j]/len(groups) - 0.035*weights[j]) * 0.7
    return tuple(round(x,9) for x in weights)


def select(task, prefixes, pools, model=None):
    return [prefix + max(pool, key=lambda tail: score(task, prefix, tail, model))
            for prefix,pool in zip(prefixes,pools)]

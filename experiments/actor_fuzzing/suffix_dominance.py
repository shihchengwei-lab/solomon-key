"""Keep a slot's old public distinguishing witnesses before improving it."""
from . import causal_suffix


def exposed(task, state, alternatives, word):
    edges, obs = task["model"]["edges"], task["model"]["observe"]
    active = [(fault, at) for fault, at, _, _ in alternatives]
    distinct = set()
    for event in word:
        state = edges[state][event]
        still = []
        for fault, at in active:
            dst = causal_suffix._step(edges, at, event, fault)
            if obs[dst] != obs[state]:
                distinct.add(fault)
            elif dst != state:
                still.append((fault, dst))
        active = still
    return distinct


def rank(task, prefix, options):
    if not options:
        return None
    incumbent = options[0]
    state, possible = causal_suffix.unresolved(task, prefix)
    masks = {s: exposed(task, state, possible, s) for s in options}
    required = masks[incumbent]
    safe = [s for s in options if masks[s] > required]
    if not safe:
        return incumbent
    return causal_suffix.rank(task, prefix, safe)

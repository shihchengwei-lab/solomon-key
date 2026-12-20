"""A fixed experimental adapter for a contract-declared representation boundary.

Only draws from the existing argument pool; cannot inspect known faults, scores
or reference outputs. With no phase declaration the original deck is returned.
"""
from collections import Counter

from goetia.hunters.vassago_machine_v2 import plan_sequences


def windows(ops):
    labels = tuple(name for name, _ in ops)
    return {labels[j:j+n] for n in (1, 2, 3) for j in range(len(labels)-n+1)}


def plan(pool, n, seed, declared=None):
    old = plan_sequences(pool, n, seed)
    cmds = pool["commands"]
    if (not declared or len(declared) != 3 or len(set(declared)) != 3
            or n < 4 or pool["max_steps"] < 3 or not pool["init"]
            or not all(cmds.get(x) for x in declared)):
        return old
    capacity = min(4, n//2)
    inits = pool["init"]
    # Fairly rotate each domain independently; choosing by a reported
    # failure or by an author's reference output is deliberately impossible.
    domains = [inits, *[cmds[op] for op in declared]]
    order = [[axis[(k + seed*(2*i+1) + i) % len(axis)] for k in range(len(axis))]
             for i, axis in enumerate(domains)]
    picks = []
    for j in range(capacity):
        ix = [axis[j % len(axis)] for axis in order]
        row = {"init": ix[0], "ops": [[op, arg] for op,arg in zip(declared,ix[1:])]}
        if row not in picks:
            picks.append(row)
    coverage = Counter(seg for row in old for seg in windows(row["ops"]))
    ranked = sorted(range(len(old)), key=lambda j: (
        sum(coverage[w] == 1 for w in windows(old[j]["ops"])),
        len(windows(old[j]["ops"])), j))
    for j, route in zip(ranked, picks):
        old[j] = route
    return old

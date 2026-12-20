"""A fixed experimental adapter for a contract-declared representation boundary.

Only draws from the existing argument pool; cannot inspect known faults, scores
or reference outputs. With no phase declaration the original deck is returned.
"""
from collections import Counter
from itertools import product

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
    centers = [seed % len(inits), seed*3+1, seed*5+1, seed*7+1]
    levels = [[repr(x) for x in axis] for axis in domains]
    combinations = list(product(*(range(len(axis)) for axis in domains)))
    counts = [Counter() for _ in domains]

    def pick_score(entry):
        fresh = sum(counts[j][levels[j][v]] == 0 for j, v in enumerate(entry))
        repeats = sum(counts[j][levels[j][v]] for j, v in enumerate(entry))
        offsets = tuple((v-centers[j]) % len(domains[j]) for j, v in enumerate(entry))
        return (-fresh, repeats, offsets)

    picks = []
    for _ in range(min(capacity, len(combinations))):
        ix = min(combinations, key=pick_score)
        combinations.remove(ix)
        for j,v in enumerate(ix):
            counts[j][levels[j][v]] += 1
        picks.append({"init": inits[ix[0]], "ops": [
            [op, axis[i]] for op,axis,i in zip(declared, domains[1:], ix[1:])]})
    coverage = Counter(seg for row in old for seg in windows(row["ops"]))
    ranked = sorted(range(len(old)), key=lambda j: (
        sum(coverage[w] == 1 for w in windows(old[j]["ops"])),
        len(windows(old[j]["ops"])), j))
    for j, route in zip(ranked, picks):
        old[j] = route
    return old

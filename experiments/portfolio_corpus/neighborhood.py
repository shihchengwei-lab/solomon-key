"""Second iteration: vary the work inside a declared representation boundary."""
from collections import Counter
from itertools import cycle

from boundary import plan, windows
from goetia.hunters.vassago_machine_v2 import plan_sequences


def focus_choices(command, capture, first, args):
    if command != "repeat":
        return args
    # A repeat should, when possible, move a different identity and use
    # different values. Compare shared input fields only, not outputs.
    shared = set(capture).intersection(first)
    ranked = sorted(args, key=lambda candidate: (
        sum(candidate.get(k) == first[k] for k in shared),
        sum(candidate.get(k) == v for k, v in first.items() if k not in shared),
    ))
    return ranked


def plan_neighborhood(pool, n, seed, workflow=None, neighbors=()):
    original = plan_sequences(pool, n, seed)
    base = plan(pool, n, seed, workflow)
    if (not workflow or not neighbors or n < 8 or pool["max_steps"] < 4
            or not all(pool["commands"].get(c) for c in workflow)):
        return base
    capture_op, transition_op, resolve_op = workflow
    cmds = pool["commands"]
    choices = [x for x in neighbors if cmds.get(x)]
    if not choices:
        return base
    owned = {i for i, (a,b) in enumerate(zip(original,base)) if a != b}
    coverage = Counter(k for row in base for k in windows(row["ops"]))
    slots = sorted((i for i in range(len(base)) if i not in owned),
                   key=lambda i: (sum(coverage[x] == 1 for x in windows(base[i]["ops"])),
                                  len(windows(base[i]["ops"])), i))
    positions = cycle([(op, before) for before in (True, False) for op in choices])
    inits = pool["init"]
    if not inits:
        return base
    selected = []
    for j in range(min(4,n//3,len(slots))):
        extra_op, before = next(positions)
        capture = cmds[capture_op][(seed+j) % len(cmds[capture_op])]
        params = cmds[transition_op]
        if extra_op == transition_op:
            # Repeated edits support an identity contrast: first change the
            # captured identity, then another. Operands still come from pool.
            focus = [x for x in params if set(x).intersection(capture)
                     and all(x[k] == capture[k] for k in set(x).intersection(capture))]
            params = focus or params
        first = params[(seed+2*j+1) % len(params)]
        opt = focus_choices("repeat" if extra_op == transition_op else "extra",
                            capture, first, cmds[extra_op])
        option = opt[(seed+j) % min(2,len(opt))] if before else opt[(seed+j) % len(opt)]
        if extra_op == transition_op:
            before = False
            option = opt[(seed+j) % min(2,len(opt))]
        resolve = cmds[resolve_op][(seed+j) % len(cmds[resolve_op])]
        bridge = [[extra_op, option],[transition_op, first]] if before else [
                  [transition_op, first],[extra_op, option]]
        row = {"init": inits[(seed+j) % len(inits)], "ops":
               [[capture_op,capture], *bridge, [resolve_op,resolve]]}
        if row not in selected and row not in base:
            selected.append(row)
    for j,row in zip(slots,selected):
        base[j] = row
    return base

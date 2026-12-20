"""Orias R4: generate semantic contrasts from public fixture metadata only."""
from collections import Counter
from itertools import product

from boundary import windows
from goetia.hunters.vassago_machine_v2 import plan_sequences
from goetia.machine import valid_plan
from repeat_boundary import add_repeats


def row(initial, *ops):
    return {"init": initial, "ops": [[name, args] for name,args in ops]}


def rotate(values, seed):
    if not values:
        return []
    shift = seed % len(values)
    return values[shift:]+values[:shift]


def spread(options, seed):
    """Round robin by axis; every axis is considered before it repeats."""
    bands = {}
    for family, probe in options:
        if probe not in bands.setdefault(family, []):
            bands[family].append(probe)
    families = rotate(list(bands), seed)
    ordered = [rotate(bands[family], seed) for family in families]
    return [lane[i] for i in range(max(map(len,ordered), default=0))
            for lane in ordered if i < len(lane)]


def overlay(pool, n, seed, base, options, slots=3):
    """Protect earlier guided slots structurally; retention is measured separately."""
    if not options or not n or slots < 1:
        return base
    old = plan_sequences(pool,n,seed)
    covered = Counter(w for r in base for w in windows(r["ops"]))
    unused = sorted((i for i in range(len(base)) if base[i] == old[i]),
                    key=lambda i: (sum(covered[w] == 1 for w in windows(base[i]["ops"])),
                                   len(windows(base[i]["ops"])),i))
    added = []
    for probe in options:
        if len(probe["ops"]) > pool["max_steps"]:
            continue
        if not valid_plan(pool,probe):
            raise ValueError("contrast is outside the frozen input pool")
        if probe not in base and probe not in added:
            added.append(probe)
        if len(added) >= slots:
            break
    for j, probe in zip(unused,added):
        base[j] = probe
    return base


def alias_reuse(pool, describe, seed):
    """Relocate a binding by reusing its former label on a different field.

    describe(initial) is a declared public field-to-label map, not a verdict.
    Generates new label/field combinations independently of known witnesses.
    """
    opts = pool["commands"]
    swap_options = opts["stage_rename"]
    by_key = {(x["field"],x["label"]):x for x in swap_options}
    out = []
    for initial in pool["init"]:
        bindings = describe(initial)
        for saved in opts["declare"]:
            src = saved["field"]
            if src not in bindings:
                continue
            original_label = bindings[src]
            for bystander in sorted(bindings.keys() - {src}):
                reuse = by_key.get((bystander,original_label))
                if reuse is None:
                    continue
                for dest in swap_options:
                    if dest["field"] != src or dest["label"] in bindings.values():
                        continue
                    for end in opts["persist"]:
                        out.append((initial["schema"],row(initial,("declare",saved),
                             ("stage_rename",dest),("stage_rename",reuse),("persist",end))))
    return spread(out,seed)


def reader_cutoff(pool, seed):
    """Vary below, at and above a declared cutoff; advance an ordinary reader."""
    opts = pool["commands"]
    out = []
    for initial in pool["init"]:
        cutoff = initial["cutoff"]
        rotations = sorted((r for r in opts["rotate"] if r["through"]>0),
                           key=lambda r:r["through"])
        # Public source model's rotation argument: smallest positive deletion
        # leaves a retained suffix. Cover it before increasingly large rotations.
        if not rotations:
            continue
        change = rotations[0]
        buckets = {"earlier": [],"equal": [],"later": []}
        for val in opts["append"]:
            t = val["timestamp"]
            buckets["earlier" if t<cutoff else "later" if t>cutoff else "equal"].append(val)
        for (label, arrivals), cap, drain, end in product(buckets.items(),opts["capture"],
                                                         opts["drain_one"],opts["resume"]):
            for arrival in arrivals:
                probe = row(initial,("capture",cap),("drain_one",drain),("append",arrival),
                            ("rotate",change),("resume",end))
                out.append((label,probe))
    # Both sides count. Reserve one of the bounded slots for each side
    # before a second initialization is chosen within an already sampled side.
    return spread(out,seed)


def planned(pool,n,seed,workflow,neighbors=(),repeat=None,contrasts=(),slots=3):
    base = add_repeats(pool,n,seed,workflow,neighbors,repeat)
    return overlay(pool,n,seed,base,contrasts,slots=slots)


def insertion_contrasts(pool, schemas, seed):
    """Compare name/ordinal collisions with unrelated insertions, using public rows."""
    ops = pool["commands"]
    out = []
    for initial, capture, edit, read in product(pool["init"],ops["capture"],
                                                ops["insert_column"],ops["resolve"]):
        layout = schemas[initial["schema"]]
        slot = capture["slot"]
        if slot >= len(layout["base"]):
            continue
        source = layout["base"][slot]
        incoming = layout["extensions"][edit["extension"]]
        same_label = source[2] == incoming[2]
        if same_label and edit["at"] == slot:
            band = "same label at position"
        elif same_label:
            band = "same label at another position"
        else:
            band = "different label"
        out.append((band,row(initial,("capture",capture),("insert_column",edit),
                             ("resolve",read))))
    return spread(out,seed)


def materialization_contrasts(pool, seed):
    """Cross legal projection shapes and retain a same-order comparison."""
    ops = pool["commands"]
    out = []
    for initial, capture, edit, read in product(pool["init"],ops["stage"],
                                                ops["alter"],ops["refresh"]):
        before, after = initial["catalog"], edit["catalog"]
        if before == after:
            shape = "same"
        elif set(after) < set(before):
            shape = "shrink"
        elif set(after) > set(before):
            shape = "expand"
        else:
            shape = "rearrange"
        pairs = capture["row"]
        values = {v for _,v in pairs}
        diversity = "distinct" if len(values)>1 else "equal"
        out.append(((shape,diversity),row(initial,("stage",capture),("alter",edit),
                                         ("refresh",read))))
    return spread(out,seed)

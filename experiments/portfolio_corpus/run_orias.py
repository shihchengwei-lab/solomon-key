"""Read-only comparison of older and revised decks; only artificial local models."""
from argparse import ArgumentParser
import importlib
import json

from reuse import exact_status
from exam import PLANS, incumbent, machine
from repeat_boundary import add_repeats
from semantic import (alias_reuse, insertion_contrasts, materialization_contrasts,
                      planned, reader_cutoff)

SEEDS = (0,1,2,17,29,43,3,5,7,61,73,89)
OLD = ("holdout_rename","holdout_reader","holdout_flink","holdout_inventory","holdout_clear")
FRESH = ("holdout_view","holdout_columns")


def settings(name,m):
    neighbors = {"holdout_rename": ("stage_rename",),
                 "holdout_reader": ("append","drain_one")}.get(name, ())
    repeat = {"holdout_reader": ("resume","straddle"),
              "holdout_clear": ("enqueue","within")}.get(name)
    return getattr(m,"NEIGHBORS",neighbors), repeat


def contrasts(name,m,pool,seed):
    if name == "holdout_rename":
        return alias_reuse(pool,lambda init:m.initial_names(init["schema"]),seed)
    if name == "holdout_reader":
        return reader_cutoff(pool,seed)
    if name == "holdout_view":
        return insertion_contrasts(pool,m.SCHEMAS,seed)
    if name == "holdout_columns":
        return materialization_contrasts(pool,seed)
    return []


def direct(m, fault):
    if set(m.DIRECT)=={"init","ops"}:
        assert len(m.FAULTS)==1
        return m.DIRECT
    return m.DIRECT[fault]


def check(name, seeds, planner=None):
    m = importlib.import_module(name)
    pool = machine.sample_pool(m)
    assert not m.EXAMPLES
    good = m.implementation()
    faults = {f:m.implementation(f) for f in m.FAULTS}
    for f, bad in faults.items():
        sample = direct(m,f)
        assert machine.valid_plan(pool,sample), (name, f)
        assert exact_status(m,good,sample) and not exact_status(m,bad,sample), (name, f)
    records = {f:{key: [] for key in ("v2","r3","candidate")} for f in faults}
    notes = {"differences": [],"losses": []}
    for seed in seeds:
        neighbors, repeat = settings(name,m)
        base = incumbent(pool,PLANS,seed)
        old = add_repeats(pool,PLANS,seed,m.WORKFLOW,neighbors,repeat)
        if planner is None:
            new = planned(pool,PLANS,seed,m.WORKFLOW,neighbors,repeat,
                          contrasts(name,m,pool,seed))
        else:
            new = planner(name,m,pool,seed,neighbors,repeat)
        assert len(base)==len(old)==len(new)==PLANS
        notes["differences"].append(sum(a!=b for a,b in zip(old,new)))
        for key, deck in (("v2",base),("r3",old),("candidate",new)):
            assert all(machine.valid_plan(pool,x) for x in deck), (name,seed,key)
            traces = [machine.as_input(x) for x in deck]
            assert all(exact_status(m,good,z) for z in traces), (name,seed,key)
            for f, bad in faults.items():
                records[f][key].append(sum(not exact_status(m,bad,z) for z in traces))
        for f,b in records.items():
            if (b["r3"][-1] or b["v2"][-1]) and not b["candidate"][-1]:
                notes["losses"].append((f,seed))
    return {"faults": records, **notes}


def run(names, seeds=SEEDS, planner=None):
    return {"seeds": seeds, "routes": PLANS, "max_steps": 12,
            "models": {name:check(name,seeds,planner) for name in names}}


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--fresh",action="store_true")
    a=p.parse_args()
    print(json.dumps(run(FRESH if a.fresh else OLD),indent=2))


if __name__=="__main__":
    main()

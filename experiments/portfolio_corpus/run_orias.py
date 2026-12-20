"""Read-only comparison of older and revised decks; only artificial local models."""
from argparse import ArgumentParser
from copy import deepcopy
import importlib
import json

from reuse import exact_status
from exam import PLANS, conjuration, incumbent, machine
from repeat_boundary import add_repeats
from semantic import (alias_reuse, insertion_contrasts, materialization_contrasts,
                      planned, reader_cutoff)
from semantic_v2 import two_sided_reader, nested_projection, display_representations
from paired_paths import index_paths, toggled_paths
from eligibility import page_probes, snapshot_paths

SEEDS = (0,1,2,17,29,43,3,5,7,61,73,89)
OLD = ("holdout_rename","holdout_reader","holdout_flink","holdout_inventory","holdout_clear")
FRESH = ("holdout_view","holdout_columns")
LATER = ("holdout_projection","holdout_rendering")
GATE = ("holdout_pagination",)
OPTIMIZERS = GATE + ("holdout_pushdown",)


def settings(name,m):
    neighbors = {"holdout_rename": ("stage_rename",),
                 "holdout_reader": ("append","drain_one")}.get(name, ())
    repeat = {"holdout_reader": ("resume","straddle"),
              "holdout_clear": ("enqueue","within")}.get(name)
    return getattr(m,"NEIGHBORS",neighbors), repeat


def contrasts(name,m,pool,seed,rev=4):
    if name == "holdout_rename":
        return alias_reuse(pool,lambda init:m.initial_names(init["schema"]),seed)
    if name == "holdout_reader":
        if rev>=5:
            return two_sided_reader(pool,seed) + reader_cutoff(pool,seed)
        return reader_cutoff(pool,seed)
    if name == "holdout_view":
        return insertion_contrasts(pool,m.SCHEMAS,seed)
    if name == "holdout_columns":
        return materialization_contrasts(pool,seed)
    if rev>=5 and name=="holdout_projection":
        return nested_projection(pool,m.FIELDS,seed)
    if rev>=5 and name=="holdout_rendering":
        if rev>=6:
            return index_paths(pool,m.VALUES[:3],m.render,seed)
        return display_representations(pool,m.VALUES[:3],m.render,seed)
    if rev>=8 and name=="holdout_pushdown":
        return snapshot_paths(pool,m.WORKFLOW,m.STATE_METADATA,seed)
    if rev>=8 and name=="holdout_pagination":
        return page_probes(pool,m.LAYOUTS,m.WORKFLOW,seed,deep=rev>=9)
    if rev>=6 and hasattr(m,"MODE_TOGGLE"):
        return toggled_paths(pool,m.WORKFLOW,m.MODE_TOGGLE,seed)
    return []


def direct(m, fault):
    if set(m.DIRECT)=={"init","ops"}:
        assert len(m.FAULTS)==1
        return m.DIRECT
    return m.DIRECT[fault]


def fresh_judge(model, funcs):
    """Compile the engine check once; each call still starts fresh state."""
    judge=machine.Reduced(model,conjuration._type_check,funcs)
    def passes(inp):
        out=judge.call(**inp)
        return all(rule["check"](inp,out) for rule in judge.RULES)
    return passes


def check(name, seeds, rev=4):
    m = importlib.import_module(name)
    pool = machine.sample_pool(m)
    assert not m.EXAMPLES
    good = m.implementation()
    faults = {f:m.implementation(f) for f in m.FAULTS}
    for f, bad in faults.items():
        sample = direct(m,f)
        assert machine.valid_plan(pool,sample), (name, f)
        assert exact_status(m,good,sample) and not exact_status(m,bad,sample), (name, f)
    check_good=fresh_judge(m,good)
    check_bad={f:fresh_judge(m,impl) for f,impl in faults.items()}
    records = {f:{key: [] for key in ("v2","r3","candidate")} for f in faults}
    notes = {"differences": [],"losses": []}
    for seed in seeds:
        neighbors, repeat = settings(name,m)
        base = incumbent(pool,PLANS,seed)
        old = add_repeats(pool,PLANS,seed,m.WORKFLOW,neighbors,repeat)
        snapshot = deepcopy(pool)
        proposals = contrasts(name,m,pool,seed,rev)
        new = planned(pool,PLANS,seed,m.WORKFLOW,neighbors,repeat,proposals)
        assert pool == snapshot
        assert new == planned(deepcopy(pool),PLANS,seed,m.WORKFLOW,neighbors,repeat,
                              deepcopy(proposals))
        if not proposals:
            assert new==old
        assert len(base)==len(old)==len(new)==PLANS
        notes["differences"].append(sum(a!=b for a,b in zip(old,new)))
        for key, deck in (("v2",base),("r3",old),("candidate",new)):
            assert all(machine.valid_plan(pool,x) for x in deck), (name,seed,key)
            traces = [machine.as_input(x) for x in deck]
            assert all(check_good(z) for z in traces), (name,seed,key)
            for f, bad in faults.items():
                records[f][key].append(sum(not check_bad[f](z) for z in traces))
        for f,b in records.items():
            if (b["r3"][-1] or b["v2"][-1]) and not b["candidate"][-1]:
                notes["losses"].append((f,seed))
    return {"faults": records, **notes}


def run(names, seeds=SEEDS, rev=4):
    return {"seeds": seeds, "routes": PLANS, "max_steps": 12,
            "revision": rev, "models": {name:check(name,seeds,rev) for name in names}}


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--board",choices=("training","fresh","later","gate","optimizers","all"),default="training")
    p.add_argument("--rev",type=int,choices=(4,5,7,8,9),default=7)
    p.add_argument("--extra", type=int, default=0, help="also include fresh seeds starting at 100")
    a=p.parse_args()
    boards={"training":OLD,"fresh":FRESH,"later":LATER,"gate":GATE,"optimizers":OPTIMIZERS,"all":OLD+FRESH+LATER+GATE}
    more=tuple(range(100,100+a.extra))
    print(json.dumps(run(boards[a.board],SEEDS+more,a.rev),indent=2))


if __name__=="__main__":
    main()

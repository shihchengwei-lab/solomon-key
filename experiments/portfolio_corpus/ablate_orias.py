"""Find the smallest allocation of the existing 14 route slots that keeps hits."""
import argparse
import importlib
import json

from run_orias import SEEDS, PLANS, contrasts, exact_status, machine, planned, settings

BOARDS=("holdout_rename","holdout_reader","holdout_view","holdout_columns",
        "holdout_projection","holdout_rendering")


def compare(names=BOARDS, seeds=SEEDS):
    summary={}
    for name in names:
        mod=importlib.import_module(name)
        pool=machine.sample_pool(mod)
        good=mod.implementation()
        mutants={f:mod.implementation(f) for f in mod.FAULTS}
        A={slots:{f:[] for f in mutants} for slots in (1,2,3)}
        extra={slots:[] for slots in (1,2,3)}
        neighbors, repeat=settings(name,mod)
        for seed in seeds:
            hints=contrasts(name,mod,pool,seed,7)
            for slots, observations in A.items():
                deck=planned(pool,PLANS,seed,mod.WORKFLOW,neighbors,repeat,hints,slots)
                traces=[machine.as_input(r) for r in deck]
                assert len(deck)==PLANS and all(machine.valid_plan(pool,r) for r in deck)
                assert all(exact_status(mod,good,t) for t in traces), (name,seed,slots)
                extra[slots].append(len({repr(t) for t in traces}))
                for f,changed in mutants.items():
                    observations[f].append(any(not exact_status(mod,changed,t) for t in traces))
        summary[name]={"caught": A, "unique_routes": extra}
    return {"seeds":seeds,"routes":PLANS,"models":summary}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--extra",type=int,default=0)
    a=p.parse_args()
    print(json.dumps(compare(seeds=SEEDS+tuple(range(100,100+a.extra))),indent=2))

"""Transfer a frozen guided planner to independently authored state machines."""
from argparse import ArgumentParser
import importlib
import json

from reuse import exact_status
from cases import CASES as TRAIN_CASES, WITNESSES
from exam import PLANS, TRIALS, conjuration, incumbent, machine
from boundary import plan
from neighborhood import plan_neighborhood
from repeat_boundary import add_repeats

SEEDS = (0, 1, 2, 17, 29, 43)
MODULES = ("holdout_flink", "holdout_rename", "holdout_reader")


def assess(model, impl, faults, workflow, witness, gen=plan, combined=False):
    assert not model.EXAMPLES
    if {"init", "ops"} == set(witness) and len(faults) == 1:
        witness = {faults[0]: witness}
    assert set(witness) == set(faults)
    for f in faults:
        assert exact_status(model, impl(), witness[f]), (model.NAME, f)
        assert not exact_status(model, impl(f), witness[f]), (model.NAME, f)
    pool = machine.sample_pool(model)
    result = {f: {"baseline": [], "candidate": []} for f in faults}
    losses = []
    for seed in SEEDS:
        old = incumbent(pool, PLANS, seed)
        new = gen(pool, PLANS, seed, workflow)
        assert old == gen(pool, PLANS, seed, None)
        for name, deck in [("baseline", old), ("candidate", new)]:
            assert len(deck) == PLANS and all(machine.valid_plan(pool, item) for item in deck)
            traces = [machine.as_input(item) for item in deck]
            assert all(exact_status(model, impl(), t) for t in traces), (model.NAME, name, seed)
            if combined:
                assert not machine.quick_judge(model, impl(), TRIALS, traces,
                                               conjuration._type_check, seed)[0]
            for f in faults:
                hits = sum(not exact_status(model, impl(f), t) for t in traces)
                entry = {"routes": hits}
                if combined:
                    entry["combined"] = machine.quick_judge(
                        model, impl(f), TRIALS, traces, conjuration._type_check, seed)[0]
                result[f][name].append(entry)
        for f, sides in result.items():
            a, b = (sides[k][-1] for k in ("baseline", "candidate"))
            if a["routes"] and not b["routes"]:
                losses.append([f, seed, "planner_only"])
            if combined and a["combined"] and not b["combined"]:
                losses.append([f, seed, "combined"])
    return {"faults": result, "losses": losses}


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--combined", action="store_true")
    p.add_argument("--train-only", action="store_true")
    p.add_argument("--neighborhood", action="store_true")
    p.add_argument("--new-holdouts", action="store_true")
    p.add_argument("--repeat", action="store_true")
    args = p.parse_args()
    t, impl, faults = TRAIN_CASES["temporal"]
    report = {"seeds": SEEDS, "routes": PLANS, "max_steps": 12,
              "trained_temporal": assess(t, impl, faults, ("interrupt", "reader", "resume"),
                                         WITNESSES["temporal"], combined=args.combined)}
    if not args.train_only:
        seen_neighbors = {"holdout_rename": ("stage_rename",),
                          "holdout_reader": ("append", "drain_one")}
        modules = (("holdout_inventory", "holdout_clear") if args.new_holdouts else MODULES)
        for mod in modules:
            m = importlib.import_module(mod)
            hints = getattr(m, "NEIGHBORS", seen_neighbors.get(mod, ()))
            repetition = {"holdout_reader": ("resume", "straddle"),
                          "holdout_clear": ("enqueue", "within")}.get(mod)
            def gen(p, n, seed, w, hints=hints, repeat=repetition):
                if args.repeat:
                    return add_repeats(p,n,seed,w,hints,repeat)
                return plan_neighborhood(p,n,seed,w,hints) if args.neighborhood else plan(p,n,seed,w)
            report[mod] = assess(m, m.implementation, m.FAULTS, m.WORKFLOW, m.DIRECT,
                                 gen=gen, combined=args.combined)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

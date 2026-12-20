"""Measure Solomon v2 and candidate decks with the actual judge."""
from argparse import ArgumentParser
from copy import deepcopy
import json
from pathlib import Path
import sys

from cases import CASES, WITNESSES, case

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parent / "portfolio_rsi")]
from exam import PLANS, SEEDS, TRIALS, conjuration, incumbent, machine
from witnesses import exact_status


def deck(model, seed, candidate=None):
    pool = machine.sample_pool(model)
    names = {k: f"c{i}" for i, k in enumerate(pool["commands"])}
    back = {v: k for k, v in names.items()}
    anon = dict(pool, commands={names[k]: values for k, values in pool["commands"].items()})
    build = incumbent if candidate is None else candidate
    rows = build(deepcopy(anon), PLANS, seed)
    assert len(rows) == PLANS and all(machine.valid_plan(anon, x) for x in rows)
    assert rows == build(deepcopy(anon), PLANS, seed), "planner is not deterministic"
    return [case(r["init"], *((back[k], args) for k, args in r["ops"])) for r in rows]


def inputs_ok():
    output = {}
    for name, (c, implementation, faults) in CASES.items():
        for fault, inp in WITNESSES[name].items():
            assert machine.valid_plan(machine.sample_pool(c), inp), (name, fault)
            assert exact_status(c, implementation(), inp), name
            assert not exact_status(c, implementation(fault), inp), (name, fault)
        assert set(WITNESSES[name]) == set(faults)
        output[name] = len(faults)
    _, good, _ = CASES["temporal"]
    # Idempotent replay is allowed; no requirement to emit each key once.
    c = CASES["temporal"][0]
    assert exact_status(c, good(), WITNESSES["temporal"]["position_without_identity"])
    c, producer, _ = CASES["handoff"]
    for ops in [("retire", "prepare", "publish", "settle"),
                ("prepare", "publish", "retire", "settle")]:
        normal = case({}, *((op, {}) for op in ops))
        assert exact_status(c, producer(), normal)
        assert exact_status(c, producer("forgot_wakeup"), normal)
    return output


def evaluate(candidate=None):
    out = {}
    for name, (model, implementation, faults) in CASES.items():
        rows = [deck(model, seed, None if candidate is None else candidate[name]) for seed in SEEDS]
        def checks(fault):
            return [machine.quick_judge(model, implementation(fault), TRIALS, d,
                                        conjuration._type_check, seed=s) for s,d in zip(SEEDS, rows)]
        controls = checks(None)
        assert not any(hit for hit, _ in controls), (name, controls)
        hits = {fault: checks(fault) for fault in faults}
        out[name] = {"correct": controls, "faults": hits}
        print(name, {key: [hit for hit, _ in val] for key,val in hits.items()}, flush=True)
    return out


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", action="store_true")
    args = parser.parse_args()
    witnesses = inputs_ok()
    data = {"budget": {"routes": PLANS, "steps": 12, "random_trials": TRIALS, "seeds": SEEDS},
            "known_replay": witnesses, "v2": evaluate()}
    if args.candidate:
        from guided import BUILDERS
        data["guided"] = evaluate(BUILDERS)
        gains, losses = [], []
        for name, case_result in data["v2"].items():
            for fault, base in case_result["faults"].items():
                new = data["guided"][name]["faults"][fault]
                if all(hit for hit,_ in new) and not all(hit for hit,_ in base):
                    gains.append([name, fault])
                losses.extend([name, fault, seed] for seed,(old,after) in zip(SEEDS,zip(base,new))
                              if old[0] and not after[0])
        assert all(gains) and not losses, (gains, losses)
        data["gains"] = gains
        data["losses"] = losses
    print(json.dumps(data, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

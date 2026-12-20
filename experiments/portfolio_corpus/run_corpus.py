"""Audit every pinned portfolio record, then evaluate local controls with Solomon."""
import importlib
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from hypothesis import strategies as st

from reuse import CHECKS, exact_status
from exam import PLANS, SEEDS, TRIALS, conjuration, incumbent, machine

HERE = Path(__file__).resolve().parent


def normal(url):
    return url.rstrip("/").split("#", 1)[0].lower()


def gather(rows):
    ids = {normal(x["source"]): x["id"] for x in rows}
    results, exclusions = {}, {}
    for name in (*("batch_" + c for c in "abcdef"), "supplement"):
        module = importlib.import_module(name)
        for c in module.CASES.values():
            i = ids[normal(c["source"])]
            assert i not in results, (i, name)
            results[i] = c
        for i, why in module.EXCLUDED.items():
            assert i not in exclusions, (i, name)
            exclusions[i] = why
    return results, exclusions


def observe_model(c):
    name, reference = c["title"], c["reference"]
    return SimpleNamespace(
        KIND="machine", NAME=name, DESCRIPTION=c["behavior"],
        SIGNATURE="def start() -> dict\ndef observe(state: dict, data: dict) -> tuple[dict, object]",
        INIT={}, COMMANDS={"observe": {"data": st.sampled_from(c["inputs"])}},
        QUERIES=[], EXAMPLES=[], MAX_STEPS=12, ALLOWED_ERRORS={},
        RULES=[{"id": "visible_behavior", "text": c["behavior"],
                "check": lambda step: reference(step["args"]["data"]) == step["result"]}],
    )


def compute(c):
    m = observe_model(c)
    good = {"start": dict, "observe": lambda state, data: (state, c["correct"](data))}
    changed = {"start": dict, "observe": lambda state, data: (state, c["changed"](data))}
    # Ensure JSON transport reflects valid inputs and real, unequal observables.
    inputs = json.loads(json.dumps(c["inputs"], allow_nan=False))
    assert len(inputs) >= 3 and len({json.dumps(x, sort_keys=True) for x in inputs}) >= 3
    different = []
    for i, data in enumerate(inputs):
        row = {"init": {}, "ops": [("observe", {"data": data})]}
        json.dumps(c["reference"](data), allow_nan=False)
        assert exact_status(m, good, row), (c["title"], data)
        if not exact_status(m, changed, row):
            different.append(i)
    assert 0 < len(different) < len(inputs), c["title"]
    pool = machine.sample_pool(m)
    seen = []
    for seed in SEEDS:
        routes = incumbent(pool, PLANS, seed)
        assert len(routes) == PLANS and all(machine.valid_plan(pool, r) for r in routes)
        traces = [machine.as_input(r) for r in routes]
        assert not machine.quick_judge(m, good, TRIALS, traces, conjuration._type_check, seed)[0], c["title"]
        seen.append(machine.quick_judge(m, changed, TRIALS, traces, conjuration._type_check, seed)[0])
    return {"mode": "new_local_model", "axis": c["axis"], "behavior": c["behavior"],
            "vectors": len(inputs), "discriminating": different, "combined_judge": seen}


def main():
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    rows = manifest["rows"]
    new, skipped = gather(rows)
    assert set(CHECKS).isdisjoint(new) and set(skipped).isdisjoint(set(new) | set(CHECKS))
    assert set(new) | set(skipped) | set(CHECKS) == {r["id"] for r in rows}, (
        sorted({r["id"] for r in rows} - (set(new) | set(skipped) | set(CHECKS))))
    assert len(rows) == len({r["source"] for r in rows}) == 60
    output = []
    for row in rows:
        i = row["id"]
        if i in skipped:
            result = {"mode": "excluded", "reason": skipped[i]}
        elif i in CHECKS:
            result = CHECKS[i]()
        else:
            result = compute(new[i])
        status = result["mode"]
        output.append({**row, **result})
        import sys
        print(i, row["title"], status, file=sys.stderr, flush=True)
    return {"corpus_source": manifest["source"], "counts": dict(Counter(r["mode"] for r in output)),
            "new_vectors": sum(r.get("vectors", 0) for r in output),
            "new_combined_caught_all_seeds": sum(
                all(r["combined_judge"]) for r in output if "combined_judge" in r),
            "rows": output}


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))

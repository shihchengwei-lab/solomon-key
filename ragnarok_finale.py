"""One report for the three remaining seats. No adversarial admission testing."""
import argparse
import copy
import inspect
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments import thompson_fixtures
from goetia import andromalius, marbas, orobas, vassago, zagan
import ragnarok_beck as beck

ROOT = Path(__file__).resolve().parent
PROBLEMS = ("offering", "rituals", "hours")
TRIAL_BUDGET = 64

# Ordinary conformance fixtures. Non-admitted fragments are only parsed by
# the static checker. No payloads or attempts to circumvent the policy.
ADMISSION = (
    ("pure", "def solve(x):\n    return x + 1\n", True),
    ("math", "import math\ndef solve(x):\n    return math.floor(x)\n", True),
    ("helper", "def twice(x):\n    return x + x\ndef solve(x):\n    return twice(x)\n", True),
    ("typed", "def solve(x: int) -> int:\n    return x\n", True),
    ("calendar-dependency", "import calendar\ndef solve(x):\n    return x\n", False),
    ("date-dependency", "import datetime\ndef solve(x):\n    return x\n", False),
    ("wrong-name", "def calculate(x):\n    return x\n", False),
    ("invalid-syntax", "def solve(x)\n    return x\n", False),
)


def forge_duel():
    from examples.vassago import contract as bench

    outcomes = {}
    with TemporaryDirectory(prefix="valhalla-forge-") as temp:
        for problem in PROBLEMS:
            path = ROOT / "examples" / problem / "contract.py"
            contract = bench._load(path, f"finale_{problem}")
            name = contract.NAME
            archive = ROOT / "inbox" / problem / "answer_1.md"
            recorded = marbas.extract_code(archive.read_text(encoding="utf-8"))
            built = inspect.getsource(getattr(thompson_fixtures, name))
            rows = [r for r, valid in beck._rows(problem, bench.PROBLEMS[problem], contract, final=True) if valid]
            refs = {}
            teams = {}
            for contestant, code in (("marbas", recorded), ("thompson", built)):
                candidate = Path(temp) / f"{contestant}_{problem}.py"
                candidate.write_text(code, encoding="utf-8")
                staged = vassago.trial(path, candidate, trials=TRIAL_BUDGET, timeout=20)
                if not staged.get("loaded") or len(staged.get("rules", ())) != len(contract.RULES):
                    raise RuntimeError(staged.get("load_error") or "試煉規則不足")
                verdict = orobas.judge([], [], staged)
                func = beck._load_func(code, name)
                refs[contestant] = [beck._observation(func, row) for row in rows]
                for row in rows:
                    value = func(**copy.deepcopy(row))
                    if not all(rule["check"](copy.deepcopy(row), copy.deepcopy(value))
                               for rule in contract.RULES):
                        raise ValueError(f"{contestant} 不符合 {problem} 保留契約")
                teams[contestant] = {"passed": verdict["passed"], "nodes": zagan.size(code),
                                     "evidence": verdict["reasons"]}
            same = refs["marbas"] == refs["thompson"]
            outcomes[problem] = {"heldout": len(rows), "same_behavior": same, **teams}
    return {"type": "functional-replay", "hypothesis_budget": TRIAL_BUDGET,
            "per_contract": outcomes,
            "matched": sum(row["same_behavior"] and row["marbas"]["passed"] and row["thompson"]["passed"]
                           for row in outcomes.values())}


def release_verdict(trial, *, admitted, previous, challenger, gain):
    # Contract verdict and adoption are distinct jobs. Windows that were not
    # measured must not be represented as successful measurements.
    if not admitted:
        return "decline_entry"
    if not trial or not trial.get("loaded") or not trial.get("rules") or not trial.get("examples"):
        return "insufficient_evidence"
    verdict = orobas.judge([], [], trial)
    if not verdict["passed"]:
        return "reject_contract"
    if not previous or challenger.keys() != previous.keys():
        return "insufficient_evidence"
    if any(ok and not challenger[k] for k, ok in previous.items()):
        return "keep_incumbent"
    return "promote" if gain > 0 else "keep_incumbent"


def verdict_round():
    good = {"loaded": True, "examples": [{"ok": True}], "rules": [{"ok": True}]}
    bad = {**good, "examples": [{"ok": False, "input": {"x": 1}, "crash": None,
                                 "got": "0", "expected": "1"}]}
    old, kept, lost = {"opening_bound": True}, {"opening_bound": True}, {"opening_bound": False}
    plans = (
        ("passed-and-improved", good, True, kept, 2, "promote"),
        ("passed-but-tied", good, True, kept, 0, "keep_incumbent"),
        ("passed-but-lost-observation", good, True, lost, 2, "keep_incumbent"),
        ("contract-fails", bad, True, kept, 2, "reject_contract"),
        ("no-entry", good, False, kept, 2, "decline_entry"),
        ("missing-trial", None, True, kept, 2, "insufficient_evidence"),
        ("missing-comparison", good, True, {}, 2, "insufficient_evidence"),
    )
    rows = []
    for name, trial, admitted, new, gain, expected in plans:
        verdict = release_verdict(trial, admitted=admitted, previous=old, challenger=new, gain=gain)
        rows.append({"case": name, "contract_passed": orobas.judge([], [], trial)["passed"] if trial else None,
                     "adoption": verdict, "expected": expected})
    return {"type": "complementary", "cases": rows,
            "matched": sum(row["adoption"] == row["expected"] for row in rows)}


def admission_round():
    rows = []
    trial = {"loaded": True, "examples": [{"ok": True}], "rules": [{"ok": True}]}
    for label, source, expected in ADMISSION:
        problems = andromalius.scan_code(source, "solve")
        admitted = not problems
        adoption = release_verdict(trial, admitted=admitted, previous={"fixture": True},
                                   challenger={"fixture": True}, gain=1)
        rows.append({"case": label, "admitted": admitted, "expected": expected,
                     "adoption": adoption, "reason": problems[0] if problems else None})
    return {"type": "static-conformance", "cases": rows,
            "matched": sum(row["admitted"] == row["expected"]
                           and row["adoption"] == ("promote" if row["expected"] else "decline_entry")
                           for row in rows)}


def campaign():
    # Collect both independent scorecards and interface checks in one report.
    return {"format": "ragnarok-finale-1",
            "series": {"einherjar": 2, "goetia": 1, "non_scoring_seats": 4},
            "forge": forge_duel(), "verdict": verdict_round(), "admission": admission_round()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = campaign()
    encoded = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        with args.out.open("x", encoding="utf-8") as f:
            f.write(encoded + "\n")
    if args.json:
        print(encoded)
    else:
        print(f"【馬巴斯 × Thompson】功能一致 {report['forge']['matched']}/{len(PROBLEMS)}")
        print(f"【歐若博司 × Liskov】裁決交接 {report['verdict']['matched']}/{len(report['verdict']['cases'])}")
        print(f"【安德雷斐斯 × 女武神】入口規則 {report['admission']['matched']}/{len(ADMISSION)}")
        print("【系列賽】英靈殿 2:1；四席為同等結果、互補或介面驗收，不另記分。")


if __name__ == "__main__":
    main()

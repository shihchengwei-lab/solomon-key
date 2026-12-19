"""Emit the role-only A/B prompts and replay immutable first-pass answers."""
import argparse
import ast
import inspect
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.role_ab.specimens import SPECIMENS
from goetia import andromalius, orobas, vassago, zagan

ROLES = {"A": "馬巴斯", "B": " Ken Thompson"}
FIXTURES = ROOT / "experiments" / "role_ab"
TRIALS = 256


def prompt(specimen, arm):
    return ("請不要呼叫工具或讀取任何檔案。只回傳一個 Python 程式碼區塊，不加說明。\n"
            f"你是工匠{ROLES[arm]}。請用 Python 寫出下面函式的實作。\n{specimen.brief}")


def _contract(specimen):
    name, arg = specimen.name, specimen.arg
    reference = inspect.getsource(specimen.reference)
    public_and_reserved = [({arg: inputs}, specimen.reference(inputs)) for inputs in specimen.examples]
    return (f"from hypothesis import strategies as st\n{reference}\n"
            f"NAME = {name!r}\nINPUTS = {{{arg!r}: {specimen.strategy}}}\n"
            f"EXAMPLES = {public_and_reserved!r}\n"
            "RULES = [{'id':'R1','text':'回傳值與獨立參照實作一致',"
            f"'check':lambda i,o:repr(o)==repr({specimen.reference.__name__}(i[{arg!r}]))}}]\n")


def grade(specimen, source):
    problems = andromalius.scan_code(source, specimen.name)
    if problems:
        return {"status": "rejected", "reason": problems, "nodes": zagan.size(source)}
    # All inputs are lists of immutable tuples. Keep the original answer
    # untouched on disk; only add the input-mutation guard in the trial copy.
    arg, name = specimen.arg, specimen.name
    wrapper = (f"\n_original = {name}\ndef {name}({arg}):\n"
               f"    before = {arg}[:]\n    out = _original({arg})\n"
               f"    if {arg} != before:\n        raise ValueError('modified input')\n    return out\n")
    with TemporaryDirectory(prefix="role-ab-") as temp:
        root = Path(temp)
        contract, answer = root / "contract.py", root / "candidate.py"
        contract.write_text(_contract(specimen), encoding="utf-8")
        answer.write_text(source + wrapper, encoding="utf-8")
        trial = vassago.trial(contract, answer, trials=TRIALS, timeout=20, use_v2=False)
    if not trial.get("loaded") or len(trial.get("rules", [])) != 1:
        return {"status": "inconclusive", "reason": [trial.get("load_error") or "裁判紀錄不完整"],
                "nodes": zagan.size(source)}
    if any(not r["ok"] and r["counterexample"].get("input") is None for r in trial["rules"]):
        return {"status": "inconclusive", "reason": ["裁判無法完成屬性測試"], "nodes": zagan.size(source)}
    verdict = orobas.judge([], [], trial)
    return {"status": "pass" if verdict["passed"] else "fail",
            "reason": verdict["reasons"], "nodes": zagan.size(source),
            "examples_passed": sum(r["ok"] for r in trial["examples"]),
            "examples_total": len(trial["examples"])}


def replay():
    pairs = {}
    for specimen in SPECIMENS:
        sources = {arm: (FIXTURES / f"{specimen.name}.{arm}.py").read_text(encoding="utf-8") for arm in ROLES}
        results = {arm: grade(specimen, source) for arm, source in sources.items()}
        a, b = (results[arm]["status"] for arm in ROLES)
        if "inconclusive" in (a, b):
            outcome = "inconclusive"
        elif a == b:
            outcome = "tie"
        else:
            outcome = "A" if a == "pass" else "B" if b == "pass" else "tie"
        try:
            same_ast = ast.dump(ast.parse(sources["A"])) == ast.dump(ast.parse(sources["B"]))
        except SyntaxError:
            same_ast = False
        pairs[specimen.name] = {"arms": results, "pair_outcome": outcome, "same_ast": same_ast}
    return {"format": "solomon-role-ab-1", "base": "f05805a40b7fd5c7b7c853e5b52c75d7f25c91dc",
            "role_labels": {arm: value.strip() for arm, value in ROLES.items()},
            "hypothesis_max_examples": TRIALS,
            "first_answers_per_arm_and_task": 1, "pairs": pairs,
            "pair_outcomes": {o: sum(p["pair_outcome"] == o for p in pairs.values())
                              for o in ("A", "B", "tie", "inconclusive")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prompt")
    p.add_argument("task", choices=[x.name for x in SPECIMENS])
    p.add_argument("arm", choices=ROLES)
    sub.add_parser("replay")
    args = parser.parse_args()
    if args.command == "prompt":
        print(prompt(next(x for x in SPECIMENS if x.name == args.task), args.arm))
    else:
        print(json.dumps(replay(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

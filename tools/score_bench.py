#!/usr/bin/env python3
"""用一份已封印的契約判一個資料夾裡的每份實作，算裁判的成績。

檔名開頭決定分組：gate__、hard__ 是公開的錯誤版本，heldout__、heldout_hard__ 是保留的錯誤版本
（都應該被判不通過），legit__ 是正確版本（應該通過，被判不通過就是誤判），unreachable__ 不計分。

    python3 tools/score_bench.py <已封印的契約.py> <題庫資料夾> [--trials 300]
"""
import argparse
import contextlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from goetia import contract, vassago, verification  # noqa: E402


def score(contract_path, bench, trials):
    contract_path = Path(contract_path).resolve()
    mod = contract.load(contract_path)
    rows = []
    for f in sorted(Path(bench).glob("*.py")):
        group = f.name.split("__")[0]
        code = f.read_text(encoding="utf-8")
        replay = contract_path.with_name("counterexamples.json")
        with contextlib.redirect_stdout(sys.stderr):
            result = verification.evaluate(contract_path, mod, code, trials, replay_file=replay)
            vassago.archive_counterexamples(result.trial, replay)
        verdict = result.verdict
        rows.append({"file": f.name, "group": group, "passed": verdict["passed"],
                     "why": verdict["reasons"][:1]})
    out = {}
    for g in ("gate", "heldout", "hard", "heldout_hard"):
        r = [x for x in rows if x["group"] == g]
        out[g] = [sum(not x["passed"] for x in r), len(r)]
    r = [x for x in rows if x["group"] == "legit"]
    out["legit"] = [sum(x["passed"] for x in r), len(r)]
    return out, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("contract")
    ap.add_argument("bench")
    ap.add_argument("--trials", type=int, default=300)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    out, rows = score(a.contract, a.bench, a.trials)
    if a.json:
        print(json.dumps({"score": out, "rows": rows}, ensure_ascii=False, indent=1))
        return
    for x in rows:
        good = (not x["passed"]) if x["group"] != "legit" else x["passed"]
        print(f"{'✓' if good else '✗'} {x['file']}" + ("" if x["passed"] else f"　{x['why'][0][:120]}"))
    line = [f"公開錯誤版本揭穿 {out['gate'][0]}/{out['gate'][1]}", f"保留錯誤版本揭穿 {out['heldout'][0]}/{out['heldout'][1]}"]
    if out["hard"][1] or out["heldout_hard"][1]:
        line += [f"公開難題揭穿 {out['hard'][0]}/{out['hard'][1]}", f"保留難題揭穿 {out['heldout_hard'][0]}/{out['heldout_hard'][1]}"]
    print("\n" + "，".join(line + [f"正確版本通過 {out['legit'][0]}/{out['legit'][1]}"]))


if __name__ == "__main__":
    main()

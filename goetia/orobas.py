"""歐若博司：最終裁決。

不用任何 AI。只看三件事的事實：封印完好、沒有作弊痕跡、範例與規則全過。
同樣的契約與同樣的程式碼，永遠得到同樣的判決。
"""


def judge(seal_problems, scan_problems, trial):
    reasons = []
    reasons += [f"Contract seal: {p}" for p in seal_problems]
    reasons += [f"Static check: {p}" for p in scan_problems]
    if trial is not None:
        if not trial.get("loaded", False):
            reasons.append(f"Could not load or run the candidate: {trial.get('load_error')}")
        for ex in trial.get("examples", []):
            if not ex["ok"] and ex.get("shown"):
                why = f"raised {ex['crash']}" if ex["crash"] else ex.get("difference", "")
                reasons.append(f"Example {ex['shown']}: {why}")
            elif not ex["ok"]:
                got = f"raised {ex['crash']}" if ex["crash"] else f"returned {ex['got']}"
                reasons.append(f"Example {ex['input']}: expected {ex['expected']}; candidate {got}")
        for r in trial.get("rules", []):
            if not r["ok"]:
                ce = r["counterexample"]
                if ce.get("shown"):
                    what = f"raised {ce['crash']}" if ce["crash"] else f"returned {ce.get('trace', ce['got'])}"
                    reasons.append(f"Rule {r['id']} ({r['text']}) failed. Counterexample: {ce['shown']}; candidate {what}")
                elif ce["input"] is None:
                    reasons.append(f"Rule {r['id']} ({r['text']}) could not complete: {ce['crash']}")
                elif ce["crash"]:
                    reasons.append(f"Rule {r['id']} ({r['text']}) failed. Counterexample: input {ce['input']}; candidate raised {ce['crash']}")
                else:
                    reasons.append(f"Rule {r['id']} ({r['text']}) failed. Counterexample: input {ce['input']}; candidate returned {ce['got']}")
        b = trial.get("benchmark")
        if b is not None and not b.get("passed"):
            reasons += [f"Benchmark: {r}" for r in b.get("reasons", [])] or ["Benchmark: did not meet the threshold"]
    return {"passed": not reasons, "reasons": reasons}


def feedback_text(verdict) -> str:
    return "The previous candidate failed:\n" + "\n".join(f"- {r}" for r in verdict["reasons"])

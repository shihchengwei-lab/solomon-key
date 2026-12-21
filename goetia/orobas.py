"""歐若博司：最終裁決。

不用任何 AI。只看三件事的事實：封印完好、沒有作弊痕跡、範例與規則全過。
同樣的契約與同樣的程式碼，永遠得到同樣的判決。
"""


from dataclasses import dataclass

PASSED, REJECTED, INCONCLUSIVE = "passed", "rejected", "inconclusive"
EXIT_CODES = {PASSED: 0, REJECTED: 1, INCONCLUSIVE: 2}


@dataclass(frozen=True)
class Outcome:
    """裁決只有三種：通過、被拒、無法判定。其他欄位都從這裡推導，不另外存。"""
    status: str
    reasons: tuple
    baseline_passed: bool   # 不算深度試煉，一般檢查是否全過

    @property
    def passed(self):
        return self.status == PASSED

    @property
    def exit_code(self):
        return EXIT_CODES[self.status]

    def as_dict(self):
        """紀錄檔和報告裡的 verdict 欄位。"""
        return {"passed": self.passed, "reasons": list(self.reasons)}


def outcome(seal_problems, scan_problems, trial, deep_requested=False) -> Outcome:
    """deep_requested：呼叫方要求了深度試煉。要求了卻沒跑完，就是無法判定，不是通過。"""
    reasons = _reasons(seal_problems, scan_problems, trial)
    deep = ((trial or {}).get("deep") or {}).get("status")
    # 深度試煉只在一般檢查全過之後才跑，所以它抓到的失敗不算一般檢查沒過
    baseline = not reasons or deep == "failed"
    if reasons:
        return Outcome(REJECTED, tuple(reasons), baseline)
    if deep_requested and deep != "passed":
        return Outcome(INCONCLUSIVE, (f"Deep trial did not complete: {deep or 'missing report'}",), baseline)
    return Outcome(PASSED, (), baseline)


def judge(seal_problems, scan_problems, trial):
    return outcome(seal_problems, scan_problems, trial).as_dict()


def _reasons(seal_problems, scan_problems, trial):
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
    return reasons


def feedback_text(verdict) -> str:
    return "The previous candidate failed:\n" + "\n".join(f"- {r}" for r in verdict["reasons"])

"""歐若博司：最終裁決。

不用任何 AI。只看三件事的事實：封印完好、沒有作弊痕跡、範例與規則全過。
同樣的契約與同樣的程式碼，永遠得到同樣的判決。
"""


def judge(seal_problems, scan_problems, trial):
    reasons = []
    reasons += [f"封印：{p}" for p in seal_problems]
    reasons += [f"作弊檢查：{p}" for p in scan_problems]
    if trial is not None:
        if not trial.get("loaded", False):
            reasons.append(f"實作載入失敗：{trial.get('load_error')}")
        for ex in trial.get("examples", []):
            if not ex["ok"] and ex.get("shown"):
                why = f"出錯 {ex['crash']}" if ex["crash"] else ex.get("difference", "")
                reasons.append(f"範例 {ex['shown']}：{why}")
            elif not ex["ok"]:
                got = f"出錯 {ex['crash']}" if ex["crash"] else f"回傳 {ex['got']}"
                reasons.append(f"範例 {ex['input']}：應該是 {ex['expected']}，實際{got}")
        for r in trial.get("rules", []):
            if not r["ok"]:
                ce = r["counterexample"]
                if ce.get("shown"):
                    what = f"程式出錯 {ce['crash']}" if ce["crash"] else f"結果是 {ce.get('trace', ce['got'])}"
                    reasons.append(f"規則 {r['id']}（{r['text']}）被打破：照 {ce['shown']} 做，{what}")
                elif ce["input"] is None:
                    reasons.append(f"規則 {r['id']}（{r['text']}）測試中斷：{ce['crash']}")
                elif ce["crash"]:
                    reasons.append(f"規則 {r['id']}（{r['text']}）：輸入 {ce['input']} 時程式出錯 {ce['crash']}")
                else:
                    reasons.append(f"規則 {r['id']}（{r['text']}）被打破：輸入 {ce['input']}，回傳 {ce['got']}")
        b = trial.get("benchmark")
        if b is not None and not b.get("passed"):
            reasons += [f"題庫：{r}" for r in b.get("reasons", [])] or ["題庫：沒有達到門檻"]
    return {"passed": not reasons, "reasons": reasons}


def feedback_text(verdict) -> str:
    return "上一版沒有通過，原因如下：\n" + "\n".join(f"- {r}" for r in verdict["reasons"])

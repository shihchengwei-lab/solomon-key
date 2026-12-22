"""給 MCP 服務用的判題和挑漏洞工具（不碰 MCP 套件本身，方便測試）。

開放的只有三件事：讀契約的公開內容、用封印好的契約判一段程式、替契約草稿挑漏洞。
不開放的：封印、解封、題庫評分。

- 只認專案資料夾（root）裡的契約檔。契約本身是 Python，會被執行，所以不讀資料夾外面的檔。
- 判題只收已封印、指紋對得上的契約：契約由人決定，AI 只能拿來驗自己的程式。
- 帶題庫（BENCHMARK）的契約是魔神自己改良用的，題庫和保留題不能被呼叫工具的 AI 反覆試探，
  所以這幾個工具一律拒絕。
"""
import contextlib
import sys
from pathlib import Path

from . import caim, contract, vassago, verification


class ToolError(Exception):
    """給呼叫方看的錯誤，訊息會原樣傳回去。"""


def _resolve(root, path):
    root = Path(root).resolve()
    p = Path(path)
    p = (p if p.is_absolute() else root / p).resolve()
    if p != root and root not in p.parents:
        raise ToolError(f"Contract path must be inside the project directory {root.name}/")
    if p.suffix != ".py" or not p.is_file():
        raise ToolError(f"Contract file not found: {path}")
    return p


def _load(root, path):
    """回傳 (路徑, 模組, 封印狀態)。封印狀態是 contract.Sealed，或說明為什麼不是的 contract.NotSealed。
    封印完好時模組來自驗過的那份內容，契約只執行一次。"""
    p = _resolve(root, path)
    try:
        sealed = contract.open_sealed(p)
    except contract.NotSealed as problem:
        sealed = problem
    with contextlib.redirect_stdout(sys.stderr):  # MCP 用標準輸出傳訊息，契約印的東西改到標準錯誤
        try:
            mod = sealed.module if isinstance(sealed, contract.Sealed) else contract.load(p)
        except Exception as e:
            raise ToolError(f"Could not load contract: {type(e).__name__}: {e}") from e
    if getattr(mod, "BENCHMARK", None) is not None:
        raise ToolError("Contracts with benchmarks are not available through MCP.")
    return p, mod, sealed


def describe(root, path):
    """契約的公開內容：簽名、用途、規則、範例，和封印狀態。"""
    _, mod, sealed = _load(root, path)
    if isinstance(sealed, contract.Sealed):
        seal = sealed.seal
        state = f"Sealed; fingerprint {seal['sha256'][:16]}…; sealed by {seal.get('sealed_by', '?')}"
    elif sealed.changed:
        state = "Changed after sealing. Review and seal again before judging."
    else:
        state = "Not sealed. You can audit the draft but cannot judge against it."
    label = "Stateful contract" if getattr(mod, "KIND", None) == "machine" else "Function"
    return f"Contract seal: {state}\n{label}: {mod.NAME}\n{contract.public_view(mod)}"


def judge(root, path, code, trials=vassago.DEFAULT_TRIALS):
    """用封印好的契約判一段 Python 實作。回傳 (是否通過, 給人看的文字)。"""
    p, _mod, sealed = _load(root, path)
    if not isinstance(sealed, contract.Sealed):
        raise ToolError(str(sealed))
    trials = max(1, min(int(trials), 2000))
    replay = p.with_name("counterexamples.json")
    with contextlib.redirect_stdout(sys.stderr):
        result = verification.evaluate(sealed, code, trials, replay_file=replay)
        trial, verdict = result.trial, result.verdict
        archived = vassago.archive_counterexamples(trial, replay)
    if verdict["passed"]:
        lines = [f"Passed. All examples and {len(trial['rules'])} rules passed."]
    else:
        lines = ["Candidate rejected:"] + [f"- {r}" for r in verdict["reasons"]]
    if archived:
        lines.append(f"Saved {archived} new counterexample(s) to counterexamples.json for replay on the next run.")
    return verdict["passed"], "\n".join(lines)


def audit(root, path, limit=10):
    """凱姆替契約挑漏洞：範例和規則矛盾、或規則太鬆讓別的答案也能過。草稿也可以用。"""
    _, mod, _sealed = _load(root, path)
    with contextlib.redirect_stdout(sys.stderr):
        conflicts, gaps = caim.audit(mod)
    lines = []
    if getattr(mod, "KIND", None) == "machine":
        for where, _exp, broken in conflicts:
            lines.append(f"Conflict: {where} violates rule(s) {', '.join(broken)}. Correct the example or the rules.")
        for where, exp, m in gaps[:limit]:
            lines.append(f"Possible gap: {where}; expected {exp}, but {m} also passes every rule. "
                         "If that is incorrect, add a rule.")
    for inp, exp, broken in ([] if getattr(mod, "KIND", None) == "machine" else conflicts):
        lines.append(f"Conflict: example {inp} → {exp!r} violates rule(s) {', '.join(broken)}. Correct the example or the rules.")
    for inp, exp, m in ([] if getattr(mod, "KIND", None) == "machine" else gaps[:limit]):
        lines.append(f"Possible gap: input {inp}; expected {exp!r}, but {m!r} also passes every rule. "
                     "If that is incorrect, add a rule.")
    if len(gaps) > limit:
        lines.append(f"{len(gaps) - limit} more possible gaps")
    if not lines:
        lines.append("No gaps found in the checked examples.")
    return not conflicts and not gaps, "\n".join(lines)

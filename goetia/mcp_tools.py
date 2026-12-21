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
        raise ToolError(f"只認專案資料夾 {root.name}/ 裡的契約檔")
    if p.suffix != ".py" or not p.is_file():
        raise ToolError(f"找不到契約檔：{path}")
    return p


def _load(root, path):
    p = _resolve(root, path)
    with contextlib.redirect_stdout(sys.stderr):  # MCP 用標準輸出傳訊息，契約印的東西改到標準錯誤
        try:
            mod = contract.load(p)
        except Exception as e:
            raise ToolError(f"契約載入失敗：{type(e).__name__}: {e}") from e
    if getattr(mod, "BENCHMARK", None) is not None:
        raise ToolError("這份契約帶題庫，是魔神自己改良用的，不開放給工具呼叫")
    return p, mod


def _sealed(p):
    seal = contract.read_seal(p)
    if not seal:
        raise ToolError("這份契約還沒封印。請由人讀過後執行 python3 solomon.py seal <契約.py>")
    if contract.fingerprint(p) != seal.get("sha256"):
        raise ToolError("契約在封印後被改過，指紋對不上。請由人檢查後重新封印")
    return seal


def describe(root, path):
    """契約的公開內容：簽名、用途、規則、範例，和封印狀態。"""
    p, mod = _load(root, path)
    seal = contract.read_seal(p)
    if not seal:
        state = "還沒封印（judge 不收，audit 可以用）"
    elif contract.fingerprint(p) != seal.get("sha256"):
        state = "封印後被改過，指紋對不上（judge 不收）"
    else:
        state = f"已封印，指紋 {seal['sha256'][:16]}…，由 {seal.get('sealed_by', '?')} 封印"
    label = "有狀態的契約" if getattr(mod, "KIND", None) == "machine" else "函式名稱"
    return f"封印狀態：{state}\n{label}：{mod.NAME}\n{contract.public_view(mod)}"


def judge(root, path, code, trials=200):
    """用封印好的契約判一段 Python 實作。回傳 (是否通過, 給人看的文字)。"""
    p, mod = _load(root, path)
    _sealed(p)
    trials = max(1, min(int(trials), 2000))
    replay = p.with_name("counterexamples.json")
    with contextlib.redirect_stdout(sys.stderr):
        result = verification.evaluate(p, mod, code, trials, replay_file=replay)
        trial, verdict = result.trial, result.verdict
        archived = vassago.archive_counterexamples(trial, replay)
    if verdict["passed"]:
        lines = [f"通過。範例和 {len(trial['rules'])} 條規則都過了（每條規則隨機測 {trials} 組以上）。"]
    else:
        lines = ["沒有通過，原因如下："] + [f"- {r}" for r in verdict["reasons"]]
    if archived:
        lines.append(f"新的反例 {archived} 組已存進 counterexamples.json，下次會先重跑。")
    return verdict["passed"], "\n".join(lines)


def audit(root, path, limit=10):
    """凱姆替契約挑漏洞：範例和規則矛盾、或規則太鬆讓別的答案也能過。草稿也可以用。"""
    _, mod = _load(root, path)
    with contextlib.redirect_stdout(sys.stderr):
        conflicts, gaps = caim.audit(mod)
    lines = []
    if getattr(mod, "KIND", None) == "machine":
        for where, _exp, broken in conflicts:
            lines.append(f"矛盾：{where} 違反了規則 {', '.join(broken)}。範例和規則至少有一個寫錯了。")
        for where, exp, m in gaps[:limit]:
            lines.append(f"漏洞：{where}，契約說是 {exp}，但改成 {m} 也能通過全部規則。"
                         "如果這個不能接受，就少了一條規則。")
    for inp, exp, broken in ([] if getattr(mod, "KIND", None) == "machine" else conflicts):
        lines.append(f"矛盾：範例 {inp} → {exp!r} 違反了規則 {', '.join(broken)}。範例和規則至少有一個寫錯了。")
    for inp, exp, m in ([] if getattr(mod, "KIND", None) == "machine" else gaps[:limit]):
        lines.append(f"漏洞：輸入 {inp}，契約說答案是 {exp!r}，但 {m!r} 也能通過全部規則。"
                     "如果這個答案不能接受，就少了一條規則。")
    if len(gaps) > limit:
        lines.append(f"（另外還有 {len(gaps) - limit} 個類似的漏洞候選）")
    if not lines:
        lines.append("找不到漏洞：每個變造過的答案都至少被一條規則擋下。")
    return not conflicts and not gaps, "\n".join(lines)

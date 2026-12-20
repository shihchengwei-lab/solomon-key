"""所羅門之印：人類讀過規則與範例後，封印契約。"""
import datetime
import json

from . import caim, contract
from .grimoire import tag


def show(mod):
    if getattr(mod, "KIND", None) == "machine":
        from . import machine
        print(f"\n有狀態的契約：{mod.NAME}\n")
        print(machine.public_view(mod))
        return
    print(f"\n契約：{mod.NAME}")
    print(f"用途：{mod.DESCRIPTION}\n")
    print("規則（實作必須永遠遵守）：")
    for r in mod.RULES:
        print(f"  {r['id']}  {r['text']}")
    if getattr(mod, "CONJURATION", False):
        from . import conjuration
        print(f"  （另有固定咒文：{conjuration.text()}）")
    if getattr(mod, "BENCHMARK_TEXT", None):
        print(f"\n題庫評分：{mod.BENCHMARK_TEXT}")
    print("\n範例（輸入 → 你認定的正確答案）：")
    for inp, out in mod.EXAMPLES:
        print(f"  {inp}  →  {out!r}")


def report_audit(mod) -> bool:
    print(f"\n{tag('caim')} 我來挑你契約的毛病……")
    conflicts, gaps = caim.audit(mod)
    if getattr(mod, "KIND", None) == "machine":
        for where, _exp, broken in conflicts:
            print(f"  ✗ {where} 違反了你自己的規則 {', '.join(broken)}。範例和規則至少有一個寫錯了。")
        for where, exp, m in gaps[:5]:
            print(f"  ? {where}：你說是 {exp}，但改成 {m} 也能通過全部規則。如果這個你不接受，就少了一條規則。")
        if len(gaps) > 5:
            print(f"  （另外還有 {len(gaps) - 5} 個類似的漏洞候選）")
        if not conflicts and not gaps:
            print("  找不到漏洞：每個變造過的答案都至少被一條規則擋下。")
        return not conflicts
    for inp, exp, broken in conflicts:
        print(f"  ✗ 範例 {inp} → {exp!r} 違反了你自己的規則 {', '.join(broken)}。"
              "範例和規則至少有一個寫錯了。")
    shown = 0
    for inp, exp, m in gaps:
        if shown < 5:
            print(f"  ? 輸入 {inp}：你說答案是 {exp!r}，但 {m!r} 也能通過全部規則。"
                  "如果這個答案你不接受，就少了一條規則。")
        shown += 1
    if shown > 5:
        print(f"  （另外還有 {shown - 5} 個類似的漏洞候選）")
    if not conflicts and not gaps:
        print("  找不到漏洞：每個變造過的答案都至少被一條規則擋下。")
    return not conflicts


def _relative(path):
    """封印檔只記相對於專案根目錄的路徑，換台電腦也一樣。"""
    from pathlib import Path
    p, root = Path(path).resolve(), Path(__file__).resolve().parents[1]
    try:
        return str(p.relative_to(root))
    except ValueError:
        return p.name


def seal(path, assume_yes=False, sealed_by="使用者本人") -> bool:
    mod = contract.load(path)
    show(mod)
    consistent = report_audit(mod)
    if not consistent:
        print(f"\n{tag('solomon')} 契約自相矛盾，不能封印。先修好再來。")
        return False
    if not assume_yes:
        ans = input(f"\n{tag('solomon')} 以上規則與範例就是你要的嗎？封印後工匠不能修改。(y/N) ")
        if ans.strip().lower() != "y":
            print("沒有封印。")
            return False
    data = {
        "contract": _relative(path),
        "sha256": contract.fingerprint(path),
        "rules": [r["id"] for r in mod.RULES],
        "sealed_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "sealed_by": sealed_by,
    }
    contract.seal_path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    contract.make_readonly(path)
    print(f"\n{tag('solomon')} 已封印。指紋 {data['sha256'][:16]}…，契約檔改為唯讀。")
    return True


def unseal(path):
    sp = contract.seal_path(path)
    if sp.exists():
        sp.unlink()
    contract.make_writable(path)
    print("已解除封印，契約可以修改了。改完記得重新封印。")

"""所羅門之印：人類讀過規則與範例後，封印契約。"""
import datetime
import json

from . import caim, contract


DEFAULT_SEALED_BY = "reviewer"


def show(mod):
    if getattr(mod, "KIND", None) == "machine":
        from . import machine
        print(f"\nStateful contract: {mod.NAME}\n")
        print(machine.public_view(mod))
        return
    print(f"\nContract: {mod.NAME}")
    print(f"Purpose: {mod.DESCRIPTION}\n")
    print("Rules the candidate must satisfy:")
    for r in mod.RULES:
        print(f"  {r['id']}  {r['text']}")
    if getattr(mod, "CONJURATION", False):
        from . import conjuration
        print(f"  Built-in rules: {conjuration.text()}")
    if getattr(mod, "BENCHMARK_TEXT", None):
        print(f"\nBenchmark: {mod.BENCHMARK_TEXT}")
    print("\nExamples (input → expected output):")
    for inp, out in mod.EXAMPLES:
        print(f"  {inp}  →  {out!r}")


def report_audit(mod) -> bool:
    print(f"\nChecking the contract for inconsistent examples and missing rules...")
    conflicts, gaps = caim.audit(mod)
    if getattr(mod, "KIND", None) == "machine":
        for where, _exp, broken in conflicts:
            print(f"  ✗ {where} violates rule(s) {', '.join(broken)}. Correct the example or the rules.")
        for where, exp, m in gaps[:5]:
            print(f"  ? {where}: expected {exp}, but {m} also passes every rule. If that is incorrect, add a rule.")
        if len(gaps) > 5:
            print(f"  {len(gaps) - 5} more possible gaps")
        if not conflicts and not gaps:
            print("  No gaps found in the checked examples.")
        return not conflicts
    for inp, exp, broken in conflicts:
        print(f"  ✗ Example {inp} → {exp!r} violates rule(s) {', '.join(broken)}. "
              "Correct the example or the rules.")
    shown = 0
    for inp, exp, m in gaps:
        if shown < 5:
            print(f"  ? Input {inp}: expected {exp!r}, but {m!r} also passes every rule. "
                  "If that is incorrect, add a rule.")
        shown += 1
    if shown > 5:
        print(f"  {shown - 5} more possible gaps")
    if not conflicts and not gaps:
        print("  No gaps found in the checked examples.")
    return not conflicts


def _relative(path):
    """封印檔只記相對於專案根目錄的路徑，換台電腦也一樣。"""
    from pathlib import Path
    p, root = Path(path).resolve(), Path(__file__).resolve().parents[1]
    try:
        return str(p.relative_to(root))
    except ValueError:
        return p.name


def seal(path, assume_yes=False, sealed_by=DEFAULT_SEALED_BY) -> bool:
    mod = contract.load(path)
    show(mod)
    consistent = report_audit(mod)
    if not consistent:
        print(f"\nCannot seal: resolve the contract conflicts first.")
        return False
    if not assume_yes:
        ans = input(f"\nSeal the reviewed rules and examples? (y/N) ")
        if ans.strip().lower() != "y":
            print("Contract not sealed.")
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
    print(f"\nContract sealed. Fingerprint: {data['sha256'][:16]}…; the file is now read-only.")
    return True


def unseal(path):
    sp = contract.seal_path(path)
    if sp.exists():
        sp.unlink()
    contract.make_writable(path)
    print("Contract unsealed. Review the changes and seal it again before judging.")

"""凱姆：封印前替契約挑毛病。

做法：拿每個範例的正確輸出，做出幾個「長得很像、但不一樣」的答案，
看你的規則會不會把它們擋下。規則全部放行的那些，就是契約的漏洞候選。
"""
import copy


def _mutants(value):
    out = []
    if isinstance(value, bool):
        out.append(not value)
    elif isinstance(value, int):
        out += [value + 1, value - 1]
    elif isinstance(value, (list, tuple)):
        kind = type(value)
        v = list(value)
        if len(v) > 1:
            out.append(kind(reversed(v)))
            out.append(kind(v[1:] + v[:1]))
            try:
                out.append(kind(sorted(v)))
            except TypeError:
                pass
        if v:
            out.append(kind(v[:-1]))
            out.append(kind(v + v[-1:]))
        for i, x in enumerate(v):
            for m in _mutants(x):
                w = copy.deepcopy(v)
                w[i] = m
                out.append(kind(w))
        if len(v) > 1 and all(isinstance(x, int) and not isinstance(x, bool) for x in v):
            for i in range(len(v)):
                for j in range(len(v)):
                    if i != j:
                        w = list(v)
                        w[i] += 1
                        w[j] -= 1
                        out.append(kind(w))
    uniq = []
    for m in out:
        if m != value and m not in uniq:
            uniq.append(m)
    return uniq


def _v2_proposals(value):
    """現行凱姆提案器：先用 hunters/caim_v5.py（最多 20 個精挑的提案，caim6 題庫通過後換上），
    再補 hunters/caim_v4.py 的大量提案，兩邊去重後最多 500 個，跟舊的變造一起用。
    v5 單獨只提 20 個，在舊題庫上會少抓；合起來不比 v4 少。更舊的版本放在 hunters/archive/。"""
    import importlib.util
    from pathlib import Path
    h = Path(__file__).with_name("hunters")
    out = []
    for i, name in enumerate(("caim_v5.py", "caim_v4.py")):
        f = h / name
        if not f.exists():
            continue
        spec = importlib.util.spec_from_file_location(f"caim_current_{i}", f)
        m = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(m)
            for p in m.propose_alternatives(copy.deepcopy(value)):
                if p not in out:
                    out.append(p)
                if len(out) >= 500:
                    return out
        except Exception:
            continue
    return out


class _TooSlow(Exception):
    pass


_ACTIVE = [False]


def _alarm(signum, frame):
    if _ACTIVE[0]:
        _ACTIVE[0] = False
        raise _TooSlow()


def _passes(rule, inp, out):
    """規則檢查最多跑 1 秒；太慢或吃光記憶體的提案一律當作被擋下（保守）。"""
    import signal
    if not hasattr(signal, "SIGALRM"):  # Windows 沒有計時訊號，就不限時
        try:
            return bool(rule["check"](copy.deepcopy(inp), copy.deepcopy(out)))
        except Exception:
            return False
    old = signal.signal(signal.SIGALRM, _alarm)
    _ACTIVE[0] = True
    signal.setitimer(signal.ITIMER_REAL, 1.0)
    try:
        return bool(rule["check"](copy.deepcopy(inp), copy.deepcopy(out)))
    except (Exception, _TooSlow):
        return False
    finally:
        _ACTIVE[0] = False
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


def _rules(mod):
    """契約自己的規則，加上固定咒文裡只看輸出就能檢查的那條（回傳型別）。"""
    rules = list(mod.RULES)
    if getattr(mod, "CONJURATION", False):
        from . import conjuration
        check = conjuration.return_check(mod.SIGNATURE)
        if check is not None:
            rules.append({"id": "C4", "text": conjuration.CLAUSES[3][1], "check": lambda i, o: check(o)})
    return rules


def audit(mod):
    """回傳 (矛盾清單, 漏洞清單)。"""
    if getattr(mod, "KIND", None) == "machine":
        from . import conjuration, machine
        return machine.audit(mod, lambda v: _mutants(v) + _v2_proposals(v), _passes, conjuration._type_check)
    conflicts, gaps = [], []
    for inp, expected in mod.EXAMPLES:
        broken = [r["id"] for r in _rules(mod) if not _passes(r, inp, expected)]
        if broken:
            conflicts.append((inp, expected, broken))
            continue
        seen = []
        for m in _mutants(expected) + _v2_proposals(expected):
            if m in seen or m == expected:
                continue
            seen.append(m)
            if all(_passes(r, inp, m) for r in _rules(mod)):
                gaps.append((inp, expected, m))
    return conflicts, gaps

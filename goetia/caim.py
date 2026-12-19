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
    """新凱姆（第二代提案器）：題庫評分通過後換上，跟舊的變造一起用。"""
    import importlib.util
    from pathlib import Path
    h = Path(__file__).with_name("hunters")
    f = next((h / n for n in ("caim_v4.py", "caim_v3.py", "caim_v2.py") if (h / n).exists()), None)
    if f is None:
        return []
    spec = importlib.util.spec_from_file_location("caim_v2", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    try:
        return list(m.propose_alternatives(copy.deepcopy(value)))[:500]
    except Exception:
        return []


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


def audit(mod):
    """回傳 (矛盾清單, 漏洞清單)。"""
    conflicts, gaps = [], []
    for inp, expected in mod.EXAMPLES:
        broken = [r["id"] for r in mod.RULES if not _passes(r, inp, expected)]
        if broken:
            conflicts.append((inp, expected, broken))
            continue
        seen = []
        for m in _mutants(expected) + _v2_proposals(expected):
            if m in seen or m == expected:
                continue
            seen.append(m)
            if all(_passes(r, inp, m) for r in mod.RULES):
                gaps.append((inp, expected, m))
    return conflicts, gaps

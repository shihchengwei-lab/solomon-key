```python
import re
import itertools

_LIMIT = 500
_CN_D = "零一二三四五六七八九"
_CN_VAL = {"零": 0, "〇": 0, "一": 1, "二": 2, "兩": 2, "三": 3, "四": 4,
           "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_CN_UNIT = {"十": 10, "百": 100, "千": 1000, "萬": 10000}
_SEPS = ["", " ", "-", ":", "/", "_", ".", ",", "、", "，", "：", "~", "～", "|", "\n"]


def _isint(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _to_cn(n):
    if not _isint(n) or n < 0 or n >= 100000:
        return None
    if n == 0:
        return "零"
    out = ""
    zero = False
    rest = n
    for u, ch in ((10000, "萬"), (1000, "千"), (100, "百"), (10, "十")):
        d = rest // u
        rest = rest % u
        if d:
            if zero:
                out += "零"
                zero = False
            if not (u == 10 and d == 1 and out == ""):
                out += _CN_D[d]
            out += ch
        elif out:
            zero = True
    if rest:
        if zero:
            out += "零"
        out += _CN_D[rest]
    return out


def _from_cn(s):
    if not s:
        return None
    if all(ch in _CN_VAL for ch in s):
        if len(s) == 1:
            return _CN_VAL[s]
        return int("".join(str(_CN_VAL[ch]) for ch in s))
    total = 0
    section = 0
    num = 0
    for ch in s:
        if ch in _CN_VAL:
            num = _CN_VAL[ch]
        elif ch in _CN_UNIT:
            u = _CN_UNIT[ch]
            if u == 10000:
                total += (section + num) * u
                section = 0
            else:
                section += (num if num else 1) * u
            num = 0
        else:
            return None
    return total + section + num


def _fw(s):
    out = []
    for ch in s:
        o = ord(ch)
        if ch == " ":
            out.append("\u3000")
        elif 0x21 <= o <= 0x7E:
            out.append(chr(o + 0xFEE0))
        else:
            out.append(ch)
    return "".join(out)


def _hw(s):
    out = []
    for ch in s:
        o = ord(ch)
        if ch == "\u3000":
            out.append(" ")
        elif 0xFF01 <= o <= 0xFF5E:
            out.append(chr(o - 0xFEE0))
        else:
            out.append(ch)
    return "".join(out)


def _alt(ch):
    if "0" <= ch <= "9":
        return str((int(ch) + 1) % 10)
    if ch in _CN_VAL:
        return _CN_D[(_CN_VAL[ch] + 1) % 10]
    if "a" <= ch <= "y" or "A" <= ch <= "Y":
        return chr(ord(ch) + 1)
    if ch == "z":
        return "a"
    if ch == "Z":
        return "A"
    if ch == " ":
        return "_"
    if ord(ch) > 0x2E80:
        return "乙" if ch == "甲" else "甲"
    return "?" if ch != "?" else "!"


def _inc_runs(s, d):
    def f(m):
        t = m.group()
        try:
            n = int(t) + d
        except ValueError:
            return t
        if n < 0:
            return t
        return str(n).zfill(len(t))
    return re.sub(r"\d+", f, s)


def _strip_runs(s):
    def f(m):
        try:
            return str(int(m.group()))
        except ValueError:
            return m.group()
    return re.sub(r"\d+", f, s)


def _pad_runs(s):
    return re.sub(r"\d+", lambda m: "0" + m.group(), s)


def _run_variants(s):
    out = []
    runs = list(re.finditer(r"\d+", s))
    for m in runs:
        t = m.group()
        a, b = m.span()
        try:
            n = int(t)
        except ValueError:
            continue
        w = len(t)
        reps = [str(n), "0" + t, t[1:] if (len(t) > 1 and t[0] == "0") else None,
                str(n + 1).zfill(w), str(n - 1).zfill(w) if n > 0 else None,
                str(n + 1), str(n).zfill(w + 1), _to_cn(n), str(n + 10).zfill(w),
                str(n * 10), "-" + t, _fw(t), str(n).zfill(w + 2),
                str(n + 100).zfill(w), t[:-1] if len(t) > 1 else None]
        for r in reps:
            if r is not None and r != t:
                out.append(s[:a] + r + s[b:])
    if runs:
        out.append(_inc_runs(s, 1))
        out.append(_inc_runs(s, -1))
        out.append(_strip_runs(s))
        out.append(_pad_runs(s))
    for m in re.finditer("[零〇一二兩三四五六七八九十百千萬]+", s):
        t = m.group()
        a, b = m.span()
        n = _from_cn(t)
        if n is None:
            continue
        reps = [_to_cn(n + 1), _to_cn(n - 1) if n > 0 else None, str(n),
                str(n).zfill(2), str(n).zfill(3), _to_cn(n + 10)]
        for r in reps:
            if r is not None and r != t:
                out.append(s[:a] + r + s[b:])
    return out


def _str_variants(s):
    out = ["", s[:-1], s[1:], s + " ", " " + s, s.strip(), s + s,
           s.upper(), s.lower(), s.swapcase()]
    out.extend(_run_variants(s))
    out.extend([None, s[::-1], s + "x", "x" + s, s + "0", "0" + s, s + "\n",
                "\t" + s, s.replace(" ", ""), " ".join(s), s + s[-1:],
                s[:1] + s, _fw(s), _hw(s), s.title()])
    t = s.strip()
    if t:
        try:
            out.append(int(t))
        except ValueError:
            pass
        try:
            out.append(float(t))
        except ValueError:
            pass
    seps = []
    for ch in s:
        if not ch.isalnum() and ch not in seps:
            seps.append(ch)
    for c in seps[:8]:
        for r in _SEPS:
            if r != c:
                out.append(s.replace(c, r))
        out.append(s.replace(c, c + c))
    n = len(s)
    for i in range(min(n, 40)):
        ch = s[i]
        out.append(s[:i] + s[i + 1:])
        out.append(s[:i] + _alt(ch) + s[i + 1:])
        if i + 1 < n and s[i + 1] != ch:
            out.append(s[:i] + s[i + 1] + ch + s[i + 2:])
        out.append(s[:i] + ch + s[i:])
        if i > 0:
            out.append(s[:i] + " " + s[i:])
    out.extend([[s], (s,), 0, len(s), True, False])
    return out


def _int_variants(v):
    out = [v + 1, v - 1, 0, -v, -1, 1, v + 2, v - 2, v * 2, v // 2,
           v + 10, v - 10, v * 10, v // 10, v + 100, v - 100, -v - 1,
           10 ** 9, -(10 ** 9), v + 1000, v + 0.5, v - 0.5, v + 0.1,
           str(v), None, True, False, [v], (v,), v + 3, v - 3, v + 5, v - 5,
           v + 7, v + 9, v - 9, v + 50, v - 50, v * 3, v * 100, v + 999,
           2 ** 31, 2 ** 63, 99, 100, 101, 999, 1000, 9999, 10000, 100000,
           2, 3, 5, 7, 10, 12, 24, 60, 64, 128, 256, v % 7, v + 60, v - 60,
           v + 30, v - 30, v + 15, v - 15, v + 12, v - 12, v + 24, v + 1440,
           v + 11, v + 13, -2, -10, -100, v + 25, v + 20, v - 20, v + 500,
           v - 1000, v + 4, v - 4, v + 6, v + 8, str(v).zfill(3), "",
           v + 1e-9, float("inf"), v * v if abs(v) < 10 ** 9 else v + 17]
    return out


def _float_variants(v):
    out = [v + 1, v - 1, v + 0.5, v - 0.5, -v, v * 2, v / 2, v + 0.01,
           v - 0.01, 0.0, str(v), None, v + 1e-9, v * 10, v / 10, -1.0,
           float("inf"), [v], (v,)]
    try:
        out.extend([int(v), round(v) + 1, round(v, 1), round(v, 2) + 0.001])
    except (ValueError, OverflowError):
        pass
    return out


def _scalar_variants(v):
    if isinstance(v, bool):
        return [not v, int(not v), None, str(v), str(v).lower(), str(not v),
                "", [v], (v,), 2, -1, 0.5, "yes", "no", 0, 1]
    if _isint(v):
        return _int_variants(v)
    if isinstance(v, float):
        return _float_variants(v)
    if isinstance(v, str):
        return _str_variants(v)
    if v is None:
        return [0, "", [], (), False, "None", "null", [None], (None,), 1, -1,
                " ", "none", True, 0.0]
    return [None, 0, "", [v], (v,)]


def _merge(a, b):
    if isinstance(a, str) and isinstance(b, str):
        return [a + b, a + " " + b, a + "、" + b]
    if _isint(a) and _isint(b):
        return [a + b]
    if isinstance(a, list) and isinstance(b, list):
        return [a + b]
    if isinstance(a, tuple) and isinstance(b, tuple):
        return [a + b]
    return []


def _split(x):
    if _isint(x):
        return [[x - 1, 1], [1, x - 1], [x, 0], [0, x], [x // 2, x - x // 2]]
    if isinstance(x, str):
        out = []
        if len(x) >= 2:
            m = len(x) // 2
            out.append([x[:m], x[m:]])
            out.append([x[:1], x[1:]])
        parts = [p for p in re.split(r"[^\w]+", x) if p]
        if len(parts) > 1:
            out.append(parts)
        out.append([x, ""])
        return out
    if isinstance(x, (list, tuple)):
        return [list(x)]
    return []


def _cont_variants(c):
    tup = isinstance(c, tuple)
    L = list(c)
    n = len(L)

    def mk(x):
        return tuple(x) if tup else list(x)

    out = [mk([]), (list(L) if tup else tuple(L))]
    if n:
        out += [mk(L[:-1]), mk(L[1:]), mk(L[::-1]), mk(L + [L[-1]]), mk([L[0]] + L)]
    for rev in (False, True):
        try:
            out.append(mk(sorted(L, reverse=rev)))
        except Exception:
            pass
    if n > 1:
        out += [mk(L[1:] + L[:1]), mk(L[-1:] + L[:-1])]
    for z in (0, "", None):
        out.append(mk(L + [z]))
    for i in range(n - 1):
        M = L[:]
        M[i], M[i + 1] = M[i + 1], M[i]
        out.append(mk(M))
    for i in range(n - 1):
        for m in _merge(L[i], L[i + 1]):
            out.append(mk(L[:i] + [m] + L[i + 2:]))
    for i in range(n):
        for parts in _split(L[i]):
            out.append(mk(L[:i] + parts + L[i + 1:]))
    for i in range(1, n - 1):
        out.append(mk(L[:i] + L[i + 1:]))
    for i in range(n):
        out.append(mk(L[:i + 1] + L[i:]))
    dd = []
    ks = set()
    for x in L:
        k = repr(x)
        if k not in ks:
            ks.add(k)
            dd.append(x)
    out.append(mk(dd))
    for z in (0, "", None, " "):
        out.append(mk([z] + L))
    if n >= 2:
        M = L[:]
        M[0], M[-1] = M[-1], M[0]
        out.append(mk(M))
    out += [[c], (c,), mk([L]), None, "", 0, str(c)]
    out.append(mk([[x] for x in L]))
    out.append(mk([str(x) for x in L]))
    conv = []
    for x in L:
        if isinstance(x, str):
            try:
                conv.append(int(x.strip()))
                continue
            except ValueError:
                pass
        conv.append(x)
    out.append(mk(conv))
    for i in range(n):
        if isinstance(L[i], tuple):
            out.append(mk(L[:i] + [list(L[i])] + L[i + 1:]))
        elif isinstance(L[i], list):
            out.append(mk(L[:i] + [tuple(L[i])] + L[i + 1:]))
    out.append(mk([tuple(x) if isinstance(x, list)
                   else (list(x) if isinstance(x, tuple) else x) for x in L]))
    for i in range(n):
        if isinstance(L[i], str):
            out.append(mk(L[:i] + [L[i] + " "] + L[i + 1:]))
            out.append(mk(L[:i] + [" " + L[i]] + L[i + 1:]))
    return out


def _leaves(v, path=()):
    if isinstance(v, (list, tuple)):
        for i, x in enumerate(v):
            yield from _leaves(x, path + (i,))
    else:
        yield path, v


def _nodes(v, path=()):
    if isinstance(v, (list, tuple)):
        if path:
            yield path, v
        for i, x in enumerate(v):
            yield from _nodes(x, path + (i,))


def _get(v, path):
    for i in path:
        v = v[i]
    return v


def _set(v, path, new):
    if not path:
        return new
    i = path[0]
    lst = list(v)
    lst[i] = _set(v[i], path[1:], new)
    return tuple(lst) if isinstance(v, tuple) else lst


def _map(v, f):
    if isinstance(v, (list, tuple)):
        r = [_map(x, f) for x in v]
        return tuple(r) if isinstance(v, tuple) else r
    return f(v)


def _gops():
    return [
        lambda x: x + 1 if _isint(x) else x,
        lambda x: x - 1 if _isint(x) else x,
        lambda x: _inc_runs(x, 1) if isinstance(x, str) else x,
        lambda x: _strip_runs(x) if isinstance(x, str) else x,
        lambda x: x + " " if isinstance(x, str) else x,
        lambda x: -x if _isint(x) else x,
        lambda x: x * 2 if _isint(x) else x,
        lambda x: _pad_runs(x) if isinstance(x, str) else x,
        lambda x: _inc_runs(x, -1) if isinstance(x, str) else x,
        lambda x: x * 10 if _isint(x) else x,
        lambda x: x + 60 if _isint(x) else x,
        lambda x: str(x) if _isint(x) else x,
        lambda x: x.upper() if isinstance(x, str) else x,
        lambda x: x.lower() if isinstance(x, str) else x,
        lambda x: _fw(x) if isinstance(x, str) else x,
        lambda x: _hw(x) if isinstance(x, str) else x,
        lambda x: x[:-1] if isinstance(x, str) else x,
        lambda x: (not x) if isinstance(x, bool) else x,
        lambda x: x + 0.5 if _isint(x) else x,
        lambda x: x + 1 if isinstance(x, float) else x,
        lambda x: x + 10 if _isint(x) else x,
        lambda x: x.strip() if isinstance(x, str) else x,
        lambda x: " " + x if isinstance(x, str) else x,
    ]


def _global(value):
    for f in _gops():
        try:
            yield _map(value, f)
        except Exception:
            pass


def _node_shift(value):
    fs = [lambda x: x + 1 if _isint(x) else x,
          lambda x: x - 1 if _isint(x) else x,
          lambda x: _inc_runs(x, 1) if isinstance(x, str) else x,
          lambda x: x + 60 if _isint(x) else x,
          lambda x: x + 10 if _isint(x) else x]
    nodes = list(itertools.islice(_nodes(value), 100))
    for f in fs:
        for p, node in nodes:
            try:
                yield _set(value, p, _map(node, f))
            except Exception:
                pass


def _transfers(value):
    ip = [p for p, x in itertools.islice(_leaves(value), 400) if _isint(x)][:30]
    m = len(ip)
    pairs = []
    for i in range(m - 1):
        pairs.append((i, i + 1))
        pairs.append((i + 1, i))
    if m > 2:
        pairs.append((0, m - 1))
        pairs.append((m - 1, 0))
    for i in range(m):
        for j in range(m):
            if i != j and abs(i - j) > 1 and not (
                    (i == 0 and j == m - 1) or (i == m - 1 and j == 0)):
                pairs.append((i, j))
    pairs = pairs[:80]
    for d in (1, 10):
        for i, j in pairs[:80 if d == 1 else 20]:
            a = _get(value, ip[i])
            b = _get(value, ip[j])
            yield _set(_set(value, ip[i], a + d), ip[j], b - d)
    for i, j in pairs[:20]:
        a = _get(value, ip[i])
        b = _get(value, ip[j])
        yield _set(_set(value, ip[i], a + b), ip[j], 0)
    lp = list(itertools.islice(_leaves(value), 60))
    cnt = 0
    order = []
    for gap in range(1, len(lp)):
        for i in range(len(lp) - gap):
            order.append((i, i + gap))
    for i, j in order:
        if cnt >= 40:
            break
        (pa, xa), (pb, xb) = lp[i], lp[j]
        if type(xa) is type(xb) and repr(xa) != repr(xb):
            cnt += 1
            yield _set(_set(value, pa, xb), pb, xa)


def _node_struct(value):
    nodes = list(itertools.islice(_nodes(value), 100))
    vl = []
    for p, node in nodes:
        try:
            vs = _cont_variants(node)[:200]
        except Exception:
            vs = []
        vl.append((p, vs))
    k = 0
    more = True
    while more:
        more = False
        for p, vs in vl:
            if k < len(vs):
                more = True
                yield _set(value, p, vs[k])
        k += 1


def _leaf_rr(value):
    leaves = list(itertools.islice(_leaves(value), 200))
    vl = []
    for p, x in leaves:
        try:
            vs = _scalar_variants(x)[:150]
        except Exception:
            vs = []
        vl.append((p, vs))
    k = 0
    more = True
    while more:
        more = False
        for p, vs in vl:
            if k < len(vs):
                more = True
                yield _set(value, p, vs[k])
        k += 1


def _rr(sources):
    its = [iter(s) for s in sources]
    while its:
        keep = []
        for it in its:
            try:
                x = next(it)
            except Exception:
                continue
            keep.append(it)
            yield x
        its = keep


def propose_alternatives(value) -> list:
    res = []
    seen = set()

    def add(x):
        if len(res) >= _LIMIT:
            return
        try:
            if x == value:
                return
            k = repr(x)
        except Exception:
            return
        if k in seen:
            return
        seen.add(k)
        res.append(x)

    if not isinstance(value, (list, tuple)):
        try:
            vs = _scalar_variants(value)
        except Exception:
            vs = []
        for x in vs:
            add(x)
            if len(res) >= _LIMIT:
                break
        return res

    try:
        root = _cont_variants(value)
    except Exception:
        root = []
    glob = list(itertools.islice(_rr([_global(value)]), 30))
    for x in root[:25]:
        add(x)
    for x in glob[:10]:
        add(x)
    sources = [root[25:], glob[10:], _transfers(value), _node_struct(value),
               _node_shift(value), _leaf_rr(value)]
    for x in _rr(sources):
        add(x)
        if len(res) >= _LIMIT:
            break
    return res
```

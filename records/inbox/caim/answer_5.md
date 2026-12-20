```python
import math
import re

_CAP = 500
_MAX_NODES = 300
_MAX_PAIRS = 400


def _is_int(x):
    return type(x) is int


def _is_seq(x):
    return isinstance(x, (list, tuple))


def _mk(node, items):
    return tuple(items) if isinstance(node, tuple) else list(items)


def _replace(root, path, new):
    if not path:
        return new
    items = list(root)
    items[path[0]] = _replace(items[path[0]], path[1:], new)
    return _mk(root, items)


def _walk(x, path=(), acc=None):
    if acc is None:
        acc = []
    if len(acc) >= _MAX_NODES:
        return acc
    acc.append((path, x))
    if _is_seq(x):
        for i, c in enumerate(x):
            _walk(c, path + (i,), acc)
    return acc


def _copy(x):
    if _is_seq(x):
        return _mk(x, [_copy(c) for c in x])
    return x


def _interleave(lists):
    out = []
    m = max((len(l) for l in lists), default=0)
    for i in range(m):
        for l in lists:
            if i < len(l):
                out.append(l[i])
    return out


def _uniq_ints(xs):
    seen = []
    for x in xs:
        if x not in seen:
            seen.append(x)
    return seen


def _ints_in(x):
    if _is_int(x):
        return [x]
    if _is_seq(x):
        r = []
        for c in x:
            r.extend(_ints_in(c))
        return r
    return []


def _first_int(x):
    r = _ints_in(x)
    return r[0] if r else None


def _shift(x, d):
    if _is_int(x):
        return x + d
    if _is_seq(x):
        return _mk(x, [_shift(c, d) for c in x])
    return x


def _scale(x, f):
    if _is_int(x):
        return x * f
    if _is_seq(x):
        return _mk(x, [_scale(c, f) for c in x])
    return x


def _deep_type(x, t):
    if _is_seq(x):
        return t(_deep_type(c, t) for c in x)
    return x


def _blank(x):
    if type(x) is bool:
        return False
    if _is_int(x):
        return 0
    if isinstance(x, str):
        return ""
    if _is_seq(x):
        return _mk(x, [])
    return None


def _step(L, unit):
    if len(L) >= 2:
        a, b = _first_int(L[-1]), _first_int(L[-2])
        if a is not None and b is not None and a != b:
            return a - b
    ints = _ints_in(L[-1]) if L else []
    if len(ints) >= 2 and max(ints) != min(ints):
        return max(ints) - min(ints)
    return unit


def _int_alts(v, unit):
    top = []
    if unit > 1:
        top += [v + unit, v - unit]
    top += [v + 1, v - 1]
    rest = [0, -v, -1, -unit, v + 2, v - 2, v * 2, v // 2, 1,
            v + 10, v - 10, v + 5, v - 5, v + 2 * unit, v - 2 * unit,
            v + 100, v - 100, v * 10, v + 3, v - 3,
            v + 30, v - 30, v + 60, v - 60, v + 15, v - 15,
            v + 1000, v - 1000, v + 50, v - 50, v + 24, v - 24,
            v + 7, v - 7, v + 12, v - 12, v + 20, v - 20,
            v + 500, v - 500, v + v // 10, v - v // 10, v * 3, v // 3,
            v * 100, v + 10 * unit, v - 10 * unit,
            10 ** 6, 10 ** 9, -10 ** 9, 2 ** 31, 2 ** 63]
    for m in (5, 10, 100, 1000):
        r = v - v % m
        rest += [r, r + m]
    rest += [v + 0.5, v - 0.5, float(v) + 0.1, str(v), None, True, False,
             [v], (v,), float("inf"), -float("inf")]
    return top, rest


def _float_alts(v):
    top = [v + 1, v - 1, v + 0.5, v - 0.5]
    rest = [0, -v, v * 2, v / 2, round(v), int(v), v + 0.01, v - 0.01,
            v + 10, v - 10, None, str(v), float("inf"), -float("inf"), True, False]
    return top, rest


def _bool_alts(v):
    return [not v], [int(not v), None, str(v), 0, 1, 2, -1, "", [], str(not v)]


def _none_alts():
    return [0], [False, "", [], (), "None", -1, 1, "null", "none", True]


def _str_alts(s):
    top, rest = [], []
    nums = list(re.finditer(r"[0-9]+", s))

    def sub_num(m, n, keep_pad=True):
        g = m.group()
        t = str(n).zfill(len(g)) if keep_pad else str(n)
        return s[:m.start()] + t + s[m.end():]

    for d in (1, -1):
        for m in nums:
            n = int(m.group()) + d
            if n >= 0:
                top.append(sub_num(m, n))
    top += ["", s + " ", s[:-1]]
    for d in (5, -5, 10, -10, 15, -15, 30, -30, 60, -60, 2, -2,
              100, -100, 12, -12, 24, -24, 1000):
        for m in nums:
            n = int(m.group()) + d
            if n >= 0:
                rest.append(sub_num(m, n))
    for m in nums:
        g = m.group()
        if len(g) > 1 and g.startswith("0"):
            rest.append(s[:m.start()] + str(int(g)) + s[m.end():])
        else:
            rest.append(s[:m.start()] + g.zfill(len(g) + 1) + s[m.end():])
        rest.append(s[:m.start()] + "-" + g + s[m.end():])
    rest += [" " + s, s.upper(), s.lower(), s.swapcase(), s.title(),
             s.strip(), s.replace(" ", ""), s[1:], s[::-1], s + s,
             (s + s[-1:]) if s else "a", s + "x", "x" + s, "x", " ",
             s.replace(":", ""), s.replace("-", ""), s.replace(":", "："),
             s + "\n", "\t" + s]
    for i, ch in enumerate(s[:30]):
        if ch in "0123456789":
            nc = str((int(ch) + 1) % 10)
        elif ch.isalpha():
            nc = chr(ord(ch) + 1)
        else:
            nc = "x" if ch != "x" else "y"
        rest.append(s[:i] + nc + s[i + 1:])
    for i in range(min(len(s) - 1, 30)):
        rest.append(s[:i] + s[i + 1] + s[i] + s[i + 2:])
    for i in range(min(len(s), 30)):
        rest.append(s[:i] + s[i + 1:])
    rest += [None, 0, [s], (s,)]
    if re.fullmatch(r"\s*-?[0-9]+\s*", s):
        rest.append(int(s))
    return top, rest


def _leaf_alts(x, unit):
    if type(x) is bool:
        return _bool_alts(x)
    if _is_int(x):
        return _int_alts(x, unit)
    if isinstance(x, float):
        return _float_alts(x)
    if x is None:
        return _none_alts()
    if isinstance(x, str):
        return _str_alts(x)
    return [None], [0, "", str(x)]


def _is_pair(a):
    return _is_seq(a) and len(a) == 2 and _is_int(a[0]) and _is_int(a[1])


def _node_alts(node, unit):
    L = list(node)
    n = len(L)

    def mk(items):
        return _mk(node, items)

    perm, drop, dup, split, shift, typ = [], [], [], [], [], []

    for i in range(n - 1):
        M = L[:]
        M[i], M[i + 1] = M[i + 1], M[i]
        perm.append(mk(M))
    if n > 2:
        perm.append(mk(L[::-1]))
        M = L[:]
        M[0], M[-1] = M[-1], M[0]
        perm.append(mk(M))
        perm.append(mk(L[1:] + L[:1]))
        perm.append(mk(L[-1:] + L[:-1]))
    try:
        perm.append(mk(sorted(L)))
    except Exception:
        pass
    try:
        perm.append(mk(sorted(L, reverse=True)))
    except Exception:
        pass
    if n <= 12:
        for i in range(n):
            for j in range(i + 2, n):
                M = L[:]
                M[i], M[j] = M[j], M[i]
                perm.append(mk(M))

    for i in range(n - 1, -1, -1):
        drop.append(mk(L[:i] + L[i + 1:]))
    if n > 1:
        drop.append(mk([]))
        drop.append(mk(L[:1]))
        drop.append(mk(L[-1:]))

    if n:
        d = _step(L, unit)
        dup.append(mk(L + [_shift(L[-1], d)]))
        dup.append(mk([_shift(L[0], -d)] + L))
        dup.append(mk(L + [L[-1]]))
        if n <= 12:
            for i in range(n):
                for j in range(n):
                    if i != j:
                        try:
                            same = L[i] == L[j]
                        except Exception:
                            same = True
                        if not same:
                            M = L[:]
                            M[i] = L[j]
                            dup.append(mk(M))
        for i in range(n):
            dup.append(mk(L[:i + 1] + [L[i]] + L[i + 1:]))
        dup.append(mk(L + [_blank(L[-1])]))
        dup.append(mk([_blank(L[0])] + L))
    dup.append(mk(L + [0]))
    dup.append(mk(L + [None]))
    dup.append(mk(L + [""]))

    for i, a in enumerate(L):
        if _is_int(a):
            half = (a // (2 * unit)) * unit
            for x in (unit, a - unit, half, 0, 1, a):
                split.append(mk(L[:i] + [a - x, x] + L[i + 1:]))
        elif _is_pair(a):
            lo, hi = a
            mid = lo + (hi - lo) // 2
            split.append(mk(L[:i] + [_mk(a, [lo, mid]), _mk(a, [mid, hi])] + L[i + 1:]))
    for i in range(n - 1):
        a, b = L[i], L[i + 1]
        if _is_int(a) and _is_int(b):
            split.append(mk(L[:i] + [a + b] + L[i + 2:]))
        elif _is_pair(a) and _is_pair(b):
            split.append(mk(L[:i] + [_mk(a, [a[0], b[1]])] + L[i + 2:]))

    if _ints_in(node):
        for d in _uniq_ints([unit, -unit, 1, -1, 2, -2, 5, -5, 10, -10, 15, -15,
                             30, -30, 60, -60, 100, -100, 1000, -1000]):
            shift.append(_shift(node, d))
        shift.append(_scale(node, 2))
        shift.append(_scale(node, -1))
        shift.append(_scale(node, 0))

    typ.append(list(L) if isinstance(node, tuple) else tuple(L))
    typ.append(_deep_type(node, list))
    typ.append(_deep_type(node, tuple))
    typ.append([node])
    if n == 1:
        typ.append(L[0])
    flat = []
    for c in L:
        if _is_seq(c):
            flat.extend(c)
        else:
            flat.append(c)
    typ.append(mk(flat))
    typ.append(None)

    return {"perm": perm, "drop": drop, "dup": dup, "split": split,
            "shift": shift, "type": typ}


def _transfers(value, nodes, unit):
    ip = [(p, x) for p, x in nodes if _is_int(x)]
    m = len(ip)
    if m < 2:
        return []

    def prio(ab):
        pa, pb = ip[ab[0]][0], ip[ab[1]][0]
        if pa[:-1] == pb[:-1]:
            r = 0
        elif len(pa) == len(pb) and pa and pa[-1] == pb[-1]:
            r = 1
        else:
            r = 2
        return (r, ab)

    pairs = [(a, b) for a in range(m) for b in range(m) if a != b]
    pairs.sort(key=prio)
    pairs = pairs[:_MAX_PAIRS]

    def third(a, b):
        va = ip[a][1]
        pa = ip[a][0]
        for x in range(m):
            if x != a and x != b and ip[x][0][:-1] == pa[:-1] and ip[x][1] != va:
                return va - ip[x][1]
        return 0

    kinds = [
        lambda a, b, va, vb: unit,
        lambda a, b, va, vb: 1 if unit != 1 else 0,
        lambda a, b, va, vb: va,
        lambda a, b, va, vb: (va - vb) // 2,
        lambda a, b, va, vb: va - vb,
        lambda a, b, va, vb: va + unit,
        lambda a, b, va, vb: third(a, b),
        lambda a, b, va, vb: 2 * unit,
        lambda a, b, va, vb: 10 * unit,
        lambda a, b, va, vb: 5 if unit == 1 else 0,
    ]
    out = []
    for kind in kinds:
        for a, b in pairs:
            va, vb = ip[a][1], ip[b][1]
            try:
                k = kind(a, b, va, vb)
            except Exception:
                k = 0
            if not k:
                continue
            v2 = _replace(value, ip[a][0], va - k)
            v2 = _replace(v2, ip[b][0], vb + k)
            out.append(v2)
    return out


def propose_alternatives(value) -> list:
    nodes = _walk(value)
    g = 0
    for _, x in nodes:
        if _is_int(x):
            g = math.gcd(g, abs(x))
    unit = g if g > 1 else 1
    if unit > 10 ** 6:
        unit = 1

    leaf_top_l, leaf_rest_l, str_top_l, str_rest_l = [], [], [], []
    cats = ["perm", "drop", "dup", "split", "shift", "type"]
    per = {c: [] for c in cats}

    for p, x in nodes:
        if _is_seq(x):
            try:
                alts = _node_alts(x, unit)
            except Exception:
                continue
            for c in cats:
                per[c].append([_replace(value, p, a) for a in alts.get(c, [])])
        else:
            try:
                top, rest = _leaf_alts(x, unit)
            except Exception:
                continue
            top = [_replace(value, p, c) for c in top]
            rest = [_replace(value, p, c) for c in rest]
            if isinstance(x, str):
                str_top_l.append(top)
                str_rest_l.append(rest)
            else:
                leaf_top_l.append(top)
                leaf_rest_l.append(rest)

    leaf_top = _interleave(leaf_top_l)
    leaf_rest = _interleave(leaf_rest_l)
    str_top = _interleave(str_top_l)
    str_rest = _interleave(str_rest_l)
    b = {c: _interleave(per[c]) for c in cats}
    try:
        xfer = _transfers(value, nodes, unit)
    except Exception:
        xfer = []

    misc = [None, [], (), 0, "", False, True, -1, 1]
    try:
        misc.append(str(value))
    except Exception:
        pass
    misc += [[value], (value,), _deep_type(value, list), _deep_type(value, tuple)]

    order = [
        leaf_top[0::2],
        xfer[0::2],
        b["perm"],
        b["drop"],
        b["shift"],
        leaf_top[1::2],
        xfer[1::2],
        b["split"],
        b["dup"],
        str_top,
        leaf_rest,
        b["type"],
        str_rest,
        misc,
    ]

    out = []
    seen = set()
    for c in _interleave(order):
        if len(out) >= _CAP:
            break
        try:
            if c == value:
                continue
            k = (type(c).__name__, repr(c))
        except Exception:
            continue
        if k in seen:
            continue
        seen.add(k)
        out.append(_copy(c))
    return out
```

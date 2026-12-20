```python
import re

_CAP = 500


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _rebuild(proto, items):
    if isinstance(proto, tuple):
        return tuple(items)
    return list(items)


def _interleave(groups):
    groups = [list(g) for g in groups]
    out = []
    longest = max((len(g) for g in groups), default=0)
    for k in range(longest):
        for g in groups:
            if k < len(g):
                out.append(g[k])
    return out


def _differs(a, b):
    try:
        return bool(a != b)
    except Exception:
        return True


def _uniq(cands, original, limit=None):
    seen = set()
    out = []
    for c in cands:
        if not _differs(c, original):
            continue
        try:
            k = (type(c).__name__, repr(c))
        except Exception:
            continue
        if k in seen:
            continue
        seen.add(k)
        out.append(c)
        if limit is not None and len(out) >= limit:
            break
    return out


def _int_variants(v):
    out = [v + 1, v - 1, -v if v else -1, 0, v + 2, v - 2, v * 2, v + 10, v - 10,
           1, -1, v // 2, v + 0.5, v - 0.5, v + 5, v - 5, v * 10, v + 100, v - 100,
           v + 3, v - 3, v + 30, v - 30, v + 60, v - 60, v + 1000, v - 1000,
           (v // 10) * 10 + 10, (v // 10) * 10, (v // 5) * 5 + 5, v * 3, v + 7, v - 7,
           10 ** 9, -(10 ** 9), 2 ** 31, 2 ** 63, float(v) + 0.25, v + 1e-9,
           str(v), True, False, None, [v], (v,), v + 24, v - 24, v + 1440, v - 1440,
           99, 9999, v + 50, v - 50, v + 500, v - 500]
    for k in range(4, 21):
        out.append(v + k)
        out.append(v - k)
    return out


def _float_variants(v):
    out = [v + 1, v - 1, -v if v else -1.0, 0.0, v + 0.5, v - 0.5, v * 2, v / 2,
           v + 0.01, v - 0.01, v + 1e-9, v - 1e-9, v + 10, v - 10, v * 10,
           v + 100, v - 100, 1e18, -1e18, str(v), None, True, False, [v], (v,)]
    try:
        out.append(int(v))
        out.append(int(v) + 1)
        out.append(round(v, 1))
        out.append(round(v, 2) + 0.001)
    except Exception:
        pass
    return out


def _bool_variants(v):
    return [not v, None, int(not v), int(v), str(v), "", [v], 2, -1, "true", "false"]


def _none_variants():
    return [0, False, "", [], (), "None", 1, -1, [None], "null", True]


def _str_variants(s):
    out = []
    runs = list(re.finditer(r"\d+", s))
    for m in runs:
        a, b = m.span()
        t = m.group()
        n = int(t)
        w = len(t)
        for nn in (n + 1, n - 1, n + 10, n - 10, n + 30, n - 30, 0, 24, 99):
            if nn < 0:
                continue
            out.append(s[:a] + str(nn).zfill(w) + s[b:])

    def apply_runs(fn):
        res = []
        last = 0
        for idx, m in enumerate(runs):
            a, b = m.span()
            t = m.group()
            nn = fn(idx, int(t))
            if nn < 0:
                return None
            res.append(s[last:a])
            res.append(str(nn).zfill(len(t)))
            last = b
        res.append(s[last:])
        return "".join(res)

    if runs:
        for fn in (lambda i, n: n + 1,
                   lambda i, n: n - 1,
                   lambda i, n: n + 1 if i % 2 == 0 else n,
                   lambda i, n: n - 1 if i % 2 == 0 else n,
                   lambda i, n: n + 30 if i % 2 == 1 else n,
                   lambda i, n: n + 2 if i % 2 == 0 else n):
            r = apply_runs(fn)
            if r is not None:
                out.append(r)
        if len(runs) >= 2:
            vals = [m.group() for m in runs]
            rv = vals[::-1]
            r = apply_runs(lambda i, n: int(rv[i]))
            if r is not None:
                out.append(r)
    out += ["", " ", s + " ", " " + s, s.upper(), s.lower(), s.swapcase(), s[::-1],
            s[:-1], s[1:], s + s, s + "x", "x" + s, s.replace(" ", ""), s.strip(),
            None, 0, s + "\n", "x", "0", [s], (s,)]
    for sep in ("-", ":", "~", ",", " ", "/", "|", "、", "～", "至"):
        if sep in s:
            parts = s.split(sep)
            out.append(sep.join(parts[::-1]))
            out.append(parts[0])
            out.append(parts[-1])
            out.append(sep.join(parts + [parts[-1]]))
    if s:
        try:
            out.append(chr(ord(s[0]) + 1) + s[1:])
            out.append(s[:-1] + chr(ord(s[-1]) + 1))
            out.append(s[:-1] + chr(max(ord(s[-1]) - 1, 32)))
        except Exception:
            pass
        if len(s) >= 2:
            out.append(s[1] + s[0] + s[2:])
    return out


def _get(v, path):
    for p in path:
        v = v[p]
    return v


def _set(v, path, new):
    if not path:
        return new
    i = path[0]
    if isinstance(v, dict):
        d = dict(v)
        d[i] = _set(v[i], path[1:], new)
        return d
    items = list(v)
    items[i] = _set(items[i], path[1:], new)
    return _rebuild(v, items)


def _leaves(v, path=(), acc=None):
    if acc is None:
        acc = []
    if len(acc) >= 60:
        return acc
    if _is_num(v):
        acc.append(path)
    elif isinstance(v, (list, tuple)):
        for i, x in enumerate(v):
            _leaves(x, path + (i,), acc)
    elif isinstance(v, dict):
        for k in v:
            _leaves(v[k], path + (k,), acc)
    return acc


def _leaf_groups(v):
    paths = _leaves(v)
    if not paths:
        return []
    vals = [_get(v, p) for p in paths]
    groups = []
    glob = []
    for f in (lambda a: a + 1, lambda a: a - 1, lambda a: a * 2, lambda a: -a,
              lambda a: 0, lambda a: a + 0.5, lambda a: a + 10):
        w = v
        for p, x in zip(paths, vals):
            w = _set(w, p, f(x))
        glob.append(w)
    groups.append(glob)
    L = len(paths)
    if L >= 2:
        def field(p):
            return (len(p), p[-1] if len(p) >= 2 else None)

        pairs = [(a, b) for a in range(L) for b in range(L) if a != b]
        pairs.sort(key=lambda ab: (0 if field(paths[ab[0]]) == field(paths[ab[1]]) else 1,
                                   abs(ab[0] - ab[1]), ab))
        pairs = pairs[:240]
        tot = sum(abs(x) for x in vals) or 1
        per = []
        for kind in ("1", "neg", "zero", "half", "tot", "2", "5", "10"):
            lst = []
            for a, b in pairs:
                x = vals[a]
                if kind == "1":
                    d = 1
                elif kind == "neg":
                    d = x + 1
                elif kind == "zero":
                    d = x
                elif kind == "half":
                    d = 0.5
                elif kind == "tot":
                    d = tot
                else:
                    d = int(kind)
                if d == 0:
                    continue
                w = _set(v, paths[a], x - d)
                w = _set(w, paths[b], vals[b] + d)
                lst.append(w)
            per.append(lst)
        groups.append(_interleave(per))
        eq = []
        for a, b in pairs:
            if a < b and field(paths[a]) == field(paths[b]):
                s = vals[a] + vals[b]
                if isinstance(s, int) and s % 2 == 0:
                    m = s // 2
                else:
                    m = s / 2
                w = _set(v, paths[a], m)
                eq.append(_set(w, paths[b], m))
                w = _set(v, paths[a], vals[b])
                eq.append(_set(w, paths[b], vals[a]))
        groups.append(eq)
    return groups


def _seq_variants(v, depth):
    items = list(v)
    n = len(items)

    def R(it):
        return _rebuild(v, it)

    struct = [R([])]
    if n:
        struct += [R(items[:-1]), R(items[1:]), R(items + [items[-1]]), R(items[::-1])]
    try:
        struct.append(R(sorted(items)))
        struct.append(R(sorted(items, reverse=True)))
    except Exception:
        pass
    struct.append(list(items) if isinstance(v, tuple) else tuple(items))
    seen = []
    uniq = []
    for x in items:
        r = repr(x)
        if r not in seen:
            seen.append(r)
            uniq.append(x)
    struct.append(R(uniq))
    struct += [R(items + items), R(items[1:] + items[:1]), R(items[-1:] + items[:-1])]
    if depth == 0:
        struct += [R([v]), None, 0, ""]
    if n and all(isinstance(x, (list, tuple)) for x in items):
        struct.append(R([y for x in items for y in x]))
    struct += [R(items + [0]), R([0] + items), R(items + [None])]
    if n >= 2:
        struct.append(R(items[:1]))
        struct.append(R(items[:n // 2]))
    if depth >= 3:
        return struct

    numg = []
    if n and all(_is_num(x) for x in items):
        span = (max(items) - min(items)) or 1
        for d in (1, -1, span, -span, 10, -10, 30, -30, 60, -60, 100, -100, 0.5, 2, -2, 5, -5):
            numg.append(R([x + d for x in items]))
        total = sum(items)
        numg += [R([x * 2 for x in items]), R([-x for x in items]), R([0] * n),
                 R([total] + [0] * (n - 1)), R([0] * (n - 1) + [total])]
        if isinstance(total, int) and total % n == 0:
            numg.append(R([total // n] * n))
        for i, x in enumerate(items):
            if x:
                numg.append(R(items[:i] + [x - 1, 1] + items[i + 1:]))
        for i in range(n - 1):
            numg.append(R(items[:i] + [items[i] + items[i + 1]] + items[i + 2:]))
        for i, x in enumerate(items):
            if x == 0:
                numg.append(R(items[:i] + items[i + 1:]))

    lim = {0: 40, 1: 20, 2: 10}.get(depth, 5)
    per = []
    allvs = []
    for i, x in enumerate(items):
        vs = _variants(x, depth + 1, lim)
        allvs.append(vs)
        per.append([R(items[:i] + [y] + items[i + 1:]) for y in vs])
    elem = _interleave(per)

    removes = [R(items[:i] + items[i + 1:]) for i in range(n)]
    dups = [R(items[:i + 1] + [items[i]] + items[i + 1:]) for i in range(n)]
    swaps = []
    for gap in range(1, n):
        for i in range(n - gap):
            j = i + gap
            if repr(items[i]) != repr(items[j]):
                it = list(items)
                it[i], it[j] = it[j], it[i]
                swaps.append(R(it))
    inserts = []
    for k in range(4):
        for i in range(n - 1, -1, -1):
            if k < len(allvs[i]):
                inserts.append(R(items[:i + 1] + [allvs[i][k]] + items[i + 1:]))
                inserts.append(R(items[:i] + [allvs[i][k]] + items[i:]))

    groups = [struct, numg, elem]
    if depth == 0:
        groups += _leaf_groups(v)
    groups += [removes, swaps, dups, inserts]
    return _interleave(groups)


def _dict_variants(v, depth):
    keys = list(v)
    out = [{}, None, list(v.values()), tuple(v.items())]
    per = []
    for k in keys:
        lst = []
        for y in _variants(v[k], depth + 1, 15):
            d = dict(v)
            d[k] = y
            lst.append(d)
        per.append(lst)
    rem = []
    for k in keys:
        d = dict(v)
        del d[k]
        rem.append(d)
    extra = [dict(v, **{"_extra": 0})] if all(isinstance(k, str) for k in keys) else []
    groups = [out, _interleave(per), rem, extra]
    if depth == 0:
        groups += _leaf_groups(v)
    return _interleave(groups)


def _variants(v, depth=0, limit=_CAP):
    if isinstance(v, bool):
        base = _bool_variants(v)
    elif isinstance(v, int):
        base = _int_variants(v)
    elif isinstance(v, float):
        base = _float_variants(v)
    elif isinstance(v, str):
        base = _str_variants(v)
    elif v is None:
        base = _none_variants()
    elif isinstance(v, (list, tuple)):
        base = _seq_variants(v, depth)
    elif isinstance(v, dict):
        base = _dict_variants(v, depth)
    else:
        base = [None, 0, "", [v], (v,)]
    return _uniq(base, v, limit)


def propose_alternatives(value) -> list:
    try:
        props = _variants(value, 0, _CAP)
    except Exception:
        props = _uniq([None, 0, "", [], (), [value], 1, -1, True, False], value, _CAP)
    return [p for p in props if _differs(p, value)][:_CAP]
```

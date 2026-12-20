```python
import re
import itertools

_LIMIT = 500


def _isnum(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _isint(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _key(x):
    if x is None:
        return ('n',)
    if isinstance(x, bool):
        return ('b', x)
    if isinstance(x, int):
        return ('i', x)
    if isinstance(x, float):
        return ('f', repr(x))
    if isinstance(x, str):
        return ('s', x)
    if isinstance(x, list):
        return ('l', tuple(_key(e) for e in x))
    if isinstance(x, tuple):
        return ('t', tuple(_key(e) for e in x))
    if isinstance(x, dict):
        pairs = [(repr(k), _key(v)) for k, v in x.items()]
        pairs.sort(key=lambda p: p[0])
        return ('d', tuple(pairs))
    return ('o', repr(x))


def _add(state, x):
    out, seen, orig, limit = state
    if len(out) >= limit:
        return
    try:
        if bool(x == orig):
            return
        k = _key(x)
        if k in seen:
            return
    except Exception:
        return
    seen.add(k)
    out.append(x)


def _drain(state, gens):
    its = [iter(g) for g in gens]
    out = state[0]
    limit = state[3]
    while its and len(out) < limit:
        alive = []
        for g in its:
            if len(out) >= limit:
                break
            try:
                x = next(g)
            except StopIteration:
                continue
            except Exception:
                continue
            _add(state, x)
            alive.append(g)
        its = alive


def _interleave(lists):
    res = []
    m = 0
    for l in lists:
        if len(l) > m:
            m = len(l)
    for i in range(m):
        for l in lists:
            if i < len(l):
                res.append(l[i])
    return res


def _int_alts(v):
    return [v + 1, v - 1, 0, -v, 1, -1, None, v * 2, v + 2, v - 2, v // 2,
            v + 10, v - 10, str(v), v + 0.5, v * 10, v + 100, v - 100,
            -v - 1, v + 5, v - 5, v * 3, 2, 3, 5, 7, 10, 99, 100, 101, 1000,
            10 ** 6, -(10 ** 6), 2 ** 31, v + 1000, v - 1000, True, False,
            [v], (v,), v - 0.5, 10 ** 9, -(10 ** 9), 60, 24, 59, 23, 12, 30]


def _float_alts(v):
    res = [v + 1, v - 1, 0.0, -v, None, v * 2, v / 2, v + 0.5, v - 0.5,
           v + 0.01, v - 0.01, 1.0, -1.0, str(v), 1e9, -1e9, 0, [v]]
    try:
        res.append(int(v))
        res.append(int(v) + 1)
        res.append(round(v, 1))
    except Exception:
        pass
    return res


def _bool_alts(v):
    return [not v, None, int(not v), 0, 1, 2, -1, str(v), "", [v], "true", "false"]


def _none_alts():
    return [0, "", False, [], (), 1, -1, "None", True, "x", 0.0, [None], {}]


def _str_alts(v):
    g1 = ["", v + "x", v[:-1], None, v[::-1], " " + v, v + " ", v.upper(),
          v.lower(), v * 2, v[1:], "x", "0", v.swapcase(), v.strip(),
          v + v[-1:], "?", 0, [v], v[:1], v.title()]
    runs = list(re.finditer(r'\d+', v))
    g2 = []
    if runs:
        def deltas(n):
            return [n + 1, n - 1, 0, 99, n + 10, n * 2, 60, 24, 59, 23, 12, 13,
                    30, n + 100, n - 10, 1, 25, 61, 31, 32, 0]
        dl = [deltas(int(m.group())) for m in runs]
        for t in range(len(dl[0])):
            for ri, m in enumerate(runs):
                s = m.group()
                nn = dl[ri][t]
                if nn < 0:
                    rep = str(nn)
                else:
                    rep = str(nn).zfill(len(s))
                g2.append(v[:m.start()] + rep + v[m.end():])
        for m in runs:
            g2.append(v[:m.start()] + str(int(m.group())) + v[m.end():])
            g2.append(v[:m.start()] + v[m.end():])
            g2.append(v[:m.start()] + m.group() + m.group() + v[m.end():])
    g3 = []
    lim = min(len(v), 24)
    for i in range(lim):
        g3.append(v[:i] + v[i + 1:])
        if i + 1 < len(v):
            g3.append(v[:i] + v[i + 1] + v[i] + v[i + 2:])
        try:
            g3.append(v[:i] + chr(ord(v[i]) + 1) + v[i + 1:])
        except Exception:
            pass
    g4 = []
    try:
        g4.append(int(v))
    except Exception:
        pass
    try:
        g4.append(float(v))
    except Exception:
        pass
    if len(runs) >= 2:
        a = runs[0]
        b = runs[-1]
        g4.append(v[:a.start()] + b.group() + v[a.end():b.start()] + a.group() + v[b.end():])
    seps = sorted(set(c for c in v if not c.isalnum()))
    for c in seps:
        for r in ['', ' ', '-', ':', '.', '/', '_', ',', c + c]:
            if r != c:
                g4.append(v.replace(c, r, 1))
                g4.append(v.replace(c, r))
        parts = v.split(c)
        if len(parts) >= 2:
            g4.append(c.join(parts[::-1]))
            g4.append(parts[0])
            g4.append(parts[-1])
    return _interleave([g1, g2, g3, g4])


def _setf(rec, f, val):
    L = list(rec)
    L[f] = val
    if isinstance(rec, list):
        return L
    return tuple(L)


def _seq_gens(v, depth):
    is_list = isinstance(v, list)
    items = list(v)
    n = len(items)

    def mk(L):
        if is_list:
            return list(L)
        return tuple(L)

    def g_struct():
        yield mk([])
        yield None
        yield mk(items[::-1])
        if n:
            yield mk(items + [items[-1]])
            yield mk(items[:1])
        yield (tuple(items) if is_list else list(items))
        yield mk(items + [None])
        yield mk(items + [0])
        if n > 1:
            yield mk(items[1:] + items[:1])
            yield mk(items[-1:] + items[:-1])
        yield mk(items * 2)
        if n:
            yield mk([items[0]] * n)
            yield mk([items[-1]] * n)
            yield mk(items[:n // 2])
            yield mk(items[n // 2:])
            yield mk([items])
        try:
            yield mk(sorted(items))
        except Exception:
            pass
        try:
            yield mk(sorted(items, reverse=True))
        except Exception:
            pass
        yield mk(items + [""])
        yield mk(items + [-1])

    def g_drop():
        for i in range(n):
            yield mk(items[:i] + items[i + 1:])

    def g_dup():
        for i in range(n):
            yield mk(items[:i + 1] + [items[i]] + items[i + 1:])

    def g_swap():
        for i in range(n - 1):
            L = list(items)
            L[i], L[i + 1] = L[i + 1], L[i]
            yield mk(L)
        idx = list(range(min(n, 25)))
        for i, j in itertools.combinations(idx, 2):
            if j == i + 1:
                continue
            L = list(items)
            L[i], L[j] = L[j], L[i]
            yield mk(L)

    def g_elem():
        if depth == 0:
            k = 30
        elif depth == 1:
            k = 12
        elif depth == 2:
            k = 6
        else:
            k = 3
        subs = []
        for e in items[:60]:
            subs.append(_alts(e, depth + 1, k))
        for r in range(k):
            for i in range(len(subs)):
                s = subs[i]
                if r < len(s):
                    L = list(items)
                    L[i] = s[r]
                    yield mk(L)

    def g_copy():
        idx = list(range(min(n, 20)))
        for i, j in itertools.permutations(idx, 2):
            L = list(items)
            L[i] = items[j]
            yield mk(L)

    def g_transfer():
        if n < 2 or not all(_isnum(x) for x in items):
            return
        idx = list(range(min(n, 20)))
        for i, j in itertools.permutations(idx, 2):
            L = list(items)
            L[i] = L[i] - 1
            L[j] = L[j] + 1
            yield mk(L)
        for i, j in itertools.permutations(idx, 2):
            L = list(items)
            L[j] = L[j] + L[i]
            L[i] = 0
            yield mk(L)
        for i, j in itertools.permutations(idx, 2):
            L = list(items)
            L[i] = -items[i]
            L[j] = items[j] + 2 * items[i]
            yield mk(L)
        for i, j in itertools.permutations(idx, 2):
            L = list(items)
            L[i] = items[i] - 10
            L[j] = items[j] + 10
            yield mk(L)

    def g_global():
        if n and all(_isnum(x) for x in items):
            yield mk([x + 1 for x in items])
            yield mk([x - 1 for x in items])
            yield mk([0 for x in items])
            yield mk([x * 2 for x in items])
            yield mk([-x for x in items])
            yield mk([sum(items)])
            yield mk(items + [0])
            yield mk([x // 2 if _isint(x) else x / 2 for x in items])
            yield mk([str(x) for x in items])
        if n and all(isinstance(x, str) for x in items):
            yield mk([x.upper() for x in items])
            yield mk([x + "x" for x in items])
            yield mk([""] * n)

    def rec_info():
        if n < 2:
            return None
        if not all(isinstance(it, (list, tuple)) for it in items):
            return None
        m = len(items[0])
        if any(len(it) != m for it in items):
            return None
        return m

    def g_rec_swap():
        m = rec_info()
        if m is None:
            return
        idx = list(range(min(n, 20)))
        for f in range(m):
            for i, j in itertools.combinations(idx, 2):
                try:
                    if items[i][f] == items[j][f]:
                        continue
                except Exception:
                    continue
                L = list(items)
                L[i] = _setf(items[i], f, items[j][f])
                L[j] = _setf(items[j], f, items[i][f])
                yield mk(L)

    def g_rec_transfer():
        m = rec_info()
        if m is None:
            return
        fields = [f for f in range(m) if all(_isnum(it[f]) for it in items)]
        idx = list(range(min(n, 20)))
        for d in (1, 10):
            for f in fields:
                for i, j in itertools.permutations(idx, 2):
                    L = list(items)
                    L[i] = _setf(items[i], f, items[i][f] - d)
                    L[j] = _setf(items[j], f, items[j][f] + d)
                    yield mk(L)
        for f in fields:
            for i, j in itertools.permutations(idx, 2):
                L = list(items)
                L[i] = _setf(items[i], f, 0)
                L[j] = _setf(items[j], f, items[j][f] + items[i][f])
                yield mk(L)

    def g_rec_copy():
        m = rec_info()
        if m is None:
            return
        idx = list(range(min(n, 20)))
        for f in range(m):
            for i, j in itertools.permutations(idx, 2):
                L = list(items)
                L[i] = _setf(items[i], f, items[j][f])
                yield mk(L)

    if depth > 6:
        return [[mk([]), None, mk(items[:-1])]]
    return [g_struct(), g_drop(), g_elem(), g_transfer(), g_rec_transfer(),
            g_swap(), g_dup(), g_rec_swap(), g_global(), g_copy(), g_rec_copy()]


def _dict_gens(v, depth):
    keys = list(v.keys())

    def g_basic():
        yield {}
        yield None
        for k in keys:
            d = dict(v)
            del d[k]
            yield d
        d = dict(v)
        d["extra"] = 0
        yield d

    def g_vals():
        kk = 12 if depth == 0 else 4
        subs = [(k, _alts(v[k], depth + 1, kk)) for k in keys[:40]]
        for r in range(kk):
            for k, s in subs:
                if r < len(s):
                    d = dict(v)
                    d[k] = s[r]
                    yield d

    return [g_basic(), g_vals()]


def _gens(x, depth):
    if x is None:
        return [_none_alts()]
    if isinstance(x, bool):
        return [_bool_alts(x)]
    if isinstance(x, int):
        return [_int_alts(x)]
    if isinstance(x, float):
        return [_float_alts(x)]
    if isinstance(x, str):
        return [_str_alts(x)]
    if isinstance(x, (list, tuple)):
        return _seq_gens(x, depth)
    if isinstance(x, dict):
        return _dict_gens(x, depth)
    return [[None, 0, "", [], -1]]


def _alts(x, depth, limit):
    state = ([], set(), x, limit)
    try:
        _drain(state, _gens(x, depth))
    except Exception:
        pass
    return state[0]


def propose_alternatives(value) -> list:
    try:
        res = _alts(value, 0, _LIMIT)
    except Exception:
        res = []
    final = []
    for x in res:
        if len(final) >= _LIMIT:
            break
        try:
            if bool(x == value):
                continue
        except Exception:
            continue
        final.append(x)
    if not final:
        for x in (None, 0, "", [], -1, "x"):
            try:
                if not bool(x == value):
                    final.append(x)
            except Exception:
                pass
    return final
```

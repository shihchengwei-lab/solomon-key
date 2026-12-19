```python
import math
import re

_MAX = 500


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _num_paths(v, pre, out, lim):
    if len(out) >= lim:
        return
    if _is_num(v):
        out.append(pre)
        return
    if isinstance(v, (list, tuple)):
        for i, x in enumerate(v):
            _num_paths(x, pre + (i,), out, lim)
    elif isinstance(v, dict):
        for k in list(v.keys()):
            _num_paths(v[k], pre + (k,), out, lim)


def _get(v, path):
    for k in path:
        v = v[k]
    return v


def _set(v, path, new):
    if not path:
        return new
    k = path[0]
    if isinstance(v, list):
        l = list(v)
        l[k] = _set(v[k], path[1:], new)
        return l
    if isinstance(v, tuple):
        l = list(v)
        l[k] = _set(v[k], path[1:], new)
        return tuple(l)
    if isinstance(v, dict):
        d = dict(v)
        d[k] = _set(v[k], path[1:], new)
        return d
    return new


def _map_nums(v, f):
    if _is_num(v):
        return f(v)
    if isinstance(v, list):
        return [_map_nums(x, f) for x in v]
    if isinstance(v, tuple):
        return tuple(_map_nums(x, f) for x in v)
    if isinstance(v, dict):
        return {k: _map_nums(x, f) for k, x in v.items()}
    return v


def _interleave(lists):
    top = max([len(l) for l in lists] + [0])
    for r in range(top):
        for l in lists:
            if r < len(l):
                yield l[r]


def _rr(cats, orig, limit):
    out = []
    seen = set()
    its = []
    for c in cats:
        try:
            its.append(iter(c))
        except Exception:
            pass
    alive = [True] * len(its)
    while len(out) < limit and any(alive):
        for ci in range(len(its)):
            if not alive[ci]:
                continue
            tries = 0
            while tries < 64:
                tries += 1
                try:
                    c = next(its[ci])
                except StopIteration:
                    alive[ci] = False
                    break
                except Exception:
                    alive[ci] = False
                    break
                try:
                    k = repr(c)
                except Exception:
                    continue
                if k in seen:
                    continue
                seen.add(k)
                try:
                    same = bool(c == orig)
                except Exception:
                    same = False
                if same:
                    continue
                out.append(c)
                break
            if len(out) >= limit:
                break
    return out


def _int_cands(n):
    c = [n + 1, n - 1, 0, -1, -n, n + 0.5, str(n), None, n * 2, n + 10,
         n - 10, 1, n + 2, n - 2, n // 2, -n - 1, n * 10, n + 100, n - 100,
         n - 0.5, True, False, [n], (n,), n + 5, n - 5, n + 3, n - 3, n * 3,
         n + 1000, n - 1000, 10 ** 9, -(10 ** 9), 2, 5, 100,
         str(n) + " ", abs(n) + 1, n * n + 1, n + 7, n - 7]
    try:
        c.append(float(n) + 0.25)
    except Exception:
        pass
    for k in range(4, 40):
        c.append(n + k)
        c.append(n - k)
    for m in (4, 5, 10, 100):
        c.append(n * m)
        c.append(n // m)
    return c


def _float_cands(x):
    c = [x + 1, x - 1, x + 0.5, x - 0.5, 0.0, -x, None, str(x), x * 2,
         x / 2, x + 0.01, x - 0.01, 1.0, -1.0, x + 10, x - 10, x * 10,
         x + 1e-9, x + 100, x + 0.1, x - 0.1]
    if math.isfinite(x):
        c.insert(6, int(x))
        c.append(int(x) + 1)
        c.append(round(x, 1))
        c.append(round(x))
        c.append(math.floor(x))
        c.append(math.ceil(x))
    c.append(float("inf"))
    c.append(float("-inf"))
    return c


def _bool_cands(b):
    return [not b, None, 2, -1, str(b), str(b).lower(), 0 if b else 1,
            [b], "yes" if not b else "no", "", "True" if not b else "False"]


def _none_cands():
    return [0, False, "", [], (), "None", 1, -1, {}, "null", 0.0, [None],
            "none", " "]


def _str_cats(s):
    cats = []
    gen = ["", s + " ", " " + s, s[:-1], s[1:], s + s, s.upper(), s.lower(),
           None, s[::-1], s + "x", "x", s.strip(), s.swapcase(), s.title(),
           s + "0", "0" + s, s[:len(s) // 2], s.replace(" ", ""), s + "\n",
           0, [s], s.capitalize(), s * 3, " ", "\u3000" + s, s + "\u3000"]
    try:
        gen.insert(3, int(s))
    except Exception:
        pass
    try:
        gen.append(float(s))
    except Exception:
        pass
    cats.append(gen)

    toks = list(re.finditer(r"\d+", s))[:6]
    per = []
    for m in toks:
        t = m.group()
        v = int(t)
        w = len(t)
        reps = [v + 1, v - 1, 0, "u", v + 10, v - 10, "z", 24, 25, 60, 99,
                v * 2, 12, 13, 23, 59, 61, 1000, "neg", v + 2, v - 2, v + 30,
                v - 30, v + 5, v - 5, "e", 1, 6, 7, 8, 18, 30]
        lst = []
        for r in reps:
            if r == "u":
                rs = str(v)
            elif r == "z":
                rs = "0" + t
            elif r == "neg":
                rs = "-" + t
            elif r == "e":
                rs = ""
            elif r < 0:
                continue
            else:
                rs = str(r).zfill(w)
            if rs != t:
                lst.append(s[:m.start()] + rs + s[m.end():])
        per.append(lst)
    if per:
        cats.append(list(_interleave(per)))

    sw = []
    t4 = toks[:4]
    for i in range(len(t4)):
        for j in range(i + 1, len(t4)):
            a, b = t4[i], t4[j]
            sw.append(s[:a.start()] + b.group() + s[a.end():b.start()]
                      + a.group() + s[b.end():])
    if toks:
        for d in (1, -1, 10, -10, 2, 60, 12, 5, -5, 100):
            def f(m, d=d):
                k = int(m.group()) + d
                if k < 0:
                    return m.group()
                return str(k).zfill(len(m.group()))
            sw.append(re.sub(r"\d+", f, s))
    if sw:
        cats.append(sw)

    seps = []
    for ch in s:
        if not ch.isalnum() and ch not in seps:
            seps.append(ch)
        if len(seps) >= 4:
            break
    sl = []
    for sep in seps:
        for r in ("-", ":", ".", "/", " ", "", "~", ",", "_", "\uff1a", "\u301c"):
            if r != sep:
                sl.append(s.replace(sep, r))
                sl.append(s.replace(sep, r, 1))
        sl.append(s.replace(sep, sep + sep))
    if sl:
        cats.append(sl)

    cl = []
    for i in range(min(len(s), 16)):
        cl.append(s[:i] + s[i + 1:])
        cl.append(s[:i] + s[i] + s[i:])
    for i in range(min(len(s) - 1, 12)):
        cl.append(s[:i] + s[i + 1] + s[i] + s[i + 2:])
    if cl:
        cats.append(cl)
    return cats


def _seq_cats(seq, depth, limit):
    items = list(seq)
    n = len(items)
    is_t = isinstance(seq, tuple)

    def mk(l):
        return tuple(l) if is_t else list(l)

    def g_elem():
        m = min(n, 40)
        if m == 0:
            return
        cap = min(60, max(8, (limit * 3) // m))
        if depth >= 2:
            cap = min(cap, 20)
        kids = [_propose(items[i], depth + 1, cap) for i in range(m)]
        top = max(len(k) for k in kids)
        for r in range(top):
            for i in range(m):
                if r < len(kids[i]):
                    l = items[:]
                    l[i] = kids[i][r]
                    yield mk(l)

    def g_transfer():
        paths = []
        _num_paths(seq, (), paths, 16)
        p = len(paths)
        if p < 2:
            return
        vals = [_get(seq, q) for q in paths]
        prio = [(0, p - 1), (p - 1, 0)]
        for i in range(p - 1):
            prio.append((i, i + 1))
            prio.append((i + 1, i))
        seenp = set()
        order = []
        for pr in prio:
            if pr not in seenp:
                seenp.add(pr)
                order.append(pr)
        rest = [(i, j) for i in range(p) for j in range(p)
                if i != j and (i, j) not in seenp]

        def amts(i):
            v = vals[i]
            out = []
            for a in [1, v + 1, v, 0.5, 2, 10, 100, v * 2, 3, 5]:
                if a != 0 and a not in out:
                    out.append(a)
            return out

        def mv(i, j, k):
            x = _set(seq, paths[i], vals[i] - k)
            return _set(x, paths[j], vals[j] + k)

        for group in (order, rest):
            for i, j in group:
                yield mv(i, j, 1)
            for r in range(1, 10):
                for i, j in group:
                    a = amts(i)
                    if r < len(a):
                        yield mv(i, j, a[r])

    def g_perm():
        if n < 2:
            return
        yield mk(items[::-1])
        try:
            s1 = sorted(items)
        except Exception:
            s1 = None
        if s1 is not None:
            yield mk(s1)
            yield mk(s1[::-1])
        for i in range(min(n - 1, 40)):
            l = items[:]
            l[i], l[i + 1] = l[i + 1], l[i]
            yield mk(l)
        l = items[:]
        l[0], l[-1] = l[-1], l[0]
        yield mk(l)
        yield mk(items[1:] + items[:1])
        yield mk(items[-1:] + items[:-1])
        for i in range(min(n, 8)):
            for j in range(i + 2, min(n, 8)):
                l = items[:]
                l[i], l[j] = l[j], l[i]
                yield mk(l)

    def g_struct():
        yield mk([])
        if n:
            yield mk(items[:-1])
            yield mk(items[1:])
            yield mk(items + items[-1:])
        yield mk(items + [0])
        yield mk([0] + items)
        yield mk(items + [None])
        if n:
            yield mk(items[:1] + items)
        yield mk(items + items)
        if n > 1:
            yield mk(items[:n // 2])
        yield list(items) if is_t else tuple(items)
        yield [seq]
        yield None
        for i in range(min(n, 40)):
            yield mk(items[:i] + items[i + 1:])
            yield mk(items[:i + 1] + [items[i]] + items[i + 1:])
        yield mk(items + [""])
        yield mk(items + [1])
        yield mk(items + [-1])
        if n:
            yield mk(items[:1])
            yield mk(items[-1:])
        yield mk(items + [[]])

    def g_eq():
        paths = []
        _num_paths(seq, (), paths, 16)
        p = len(paths)
        vals = [_get(seq, q) for q in paths]
        for i in range(p):
            for j in range(p):
                if i == j or vals[i] == vals[j]:
                    continue
                d = vals[i] - vals[j]
                for k in list(range(p - 1, -1, -1)):
                    if k != i and k != j:
                        x = _set(seq, paths[i], vals[j])
                        yield _set(x, paths[k], vals[k] + d)
                        break
        for i in range(min(n, 10)):
            for j in range(min(n, 10)):
                if i != j:
                    try:
                        diff = items[i] != items[j]
                    except Exception:
                        diff = True
                    if diff:
                        l = items[:]
                        l[i] = items[j]
                        yield mk(l)
        for i in range(p):
            for j in range(p):
                if i != j and vals[i] != vals[j]:
                    yield _set(seq, paths[i], vals[j])

    def g_glob():
        fs = [lambda x: x + 1, lambda x: x - 1, lambda x: 0,
              lambda x: x * 2, lambda x: -x, lambda x: x + 10,
              lambda x: x - 10, lambda x: 1, lambda x: x + 0.5,
              lambda x: str(x),
              lambda x: x // 2 if isinstance(x, int) else x / 2,
              lambda x: x + 100, lambda x: x - 100, lambda x: x * 10,
              lambda x: x + 2, lambda x: x - 2, lambda x: -1]
        for f in fs:
            yield _map_nums(seq, f)
        paths = []
        _num_paths(seq, (), paths, 16)
        for i in range(1, len(paths)):
            x = seq
            for q in paths[i:]:
                x = _set(x, q, _get(seq, q) + 1)
            yield x
            x = seq
            for q in paths[:i]:
                x = _set(x, q, _get(seq, q) - 1)
            yield x

    def g_split():
        for i in range(min(n, 20)):
            v = items[i]
            if _is_num(v):
                yield mk(items[:i] + [v, 0] + items[i + 1:])
                yield mk(items[:i] + [v - 1, 1] + items[i + 1:])
                yield mk(items[:i] + [0, v] + items[i + 1:])
                yield mk(items[:i] + [1, v - 1] + items[i + 1:])
        for i in range(min(n - 1, 20)):
            a, b = items[i], items[i + 1]
            if _is_num(a) and _is_num(b):
                yield mk(items[:i] + [a + b] + items[i + 2:])

    def g_whole():
        yield None
        yield ""
        yield 0
        yield False
        yield str(seq)
        yield {}
        yield mk([None] * n) if n else mk([None])

    return [g_elem(), g_transfer(), g_perm(), g_struct(), g_eq(),
            g_glob(), g_split(), g_whole()]


def _dict_cats(d, depth, limit):
    keys = list(d.keys())

    def g_val():
        m = min(len(keys), 30)
        if m == 0:
            return
        cap = min(40, max(6, (limit * 2) // m))
        kids = [_propose(d[keys[i]], depth + 1, cap) for i in range(m)]
        top = max(len(k) for k in kids)
        for r in range(top):
            for i in range(m):
                if r < len(kids[i]):
                    nd = dict(d)
                    nd[keys[i]] = kids[i][r]
                    yield nd

    def g_struct():
        yield {}
        yield None
        for k in keys[:30]:
            nd = dict(d)
            del nd[k]
            yield nd
        nd = dict(d)
        nd["x"] = 0
        yield nd
        yield list(d.values())
        yield list(d.items())

    def g_num():
        paths = []
        _num_paths(d, (), paths, 16)
        vals = [_get(d, q) for q in paths]
        p = len(paths)
        for i in range(p):
            for j in range(p):
                if i != j:
                    x = _set(d, paths[i], vals[i] - 1)
                    yield _set(x, paths[j], vals[j] + 1)
        for f in (lambda x: x + 1, lambda x: x - 1, lambda x: 0,
                  lambda x: -x, lambda x: x * 2):
            yield _map_nums(d, f)

    return [g_val(), g_num(), g_struct()]


def _propose(x, depth, limit):
    try:
        if depth > 4:
            cats = [[None, 0, "", []]]
        elif isinstance(x, bool):
            cats = [_bool_cands(x)]
        elif isinstance(x, int):
            cats = [_int_cands(x)]
        elif isinstance(x, float):
            cats = [_float_cands(x)]
        elif isinstance(x, str):
            cats = _str_cats(x)
        elif x is None:
            cats = [_none_cands()]
        elif isinstance(x, (list, tuple)):
            cats = _seq_cats(x, depth, limit)
        elif isinstance(x, dict):
            cats = _dict_cats(x, depth, limit)
        else:
            cats = [[None, 0, "", str(x)]]
    except Exception:
        cats = [[None, 0, "", [], False]]
    return _rr(cats, x, limit)


def propose_alternatives(value) -> list:
    try:
        out = _propose(value, 0, _MAX)
    except Exception:
        out = []
    res = []
    for c in out:
        try:
            if c == value:
                continue
        except Exception:
            pass
        res.append(c)
        if len(res) >= _MAX:
            break
    if not res:
        for c in (None, 0, "x", [], -1, "", False):
            try:
                if c == value:
                    continue
            except Exception:
                pass
            res.append(c)
    return res[:_MAX]
```

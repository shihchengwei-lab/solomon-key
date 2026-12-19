```python
import re

_LIMIT = 500


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _key(v):
    if v is None:
        return ('N',)
    if isinstance(v, bool):
        return ('b', v)
    if isinstance(v, int):
        return ('i', v)
    if isinstance(v, float):
        return ('f', repr(v))
    if isinstance(v, str):
        return ('s', v)
    if isinstance(v, list):
        return ('l', tuple(_key(x) for x in v))
    if isinstance(v, tuple):
        return ('t', tuple(_key(x) for x in v))
    return ('o', repr(v))


def _uniq(items):
    seen = set()
    res = []
    for it in items:
        try:
            k = _key(it)
        except Exception:
            continue
        if k in seen:
            continue
        seen.add(k)
        res.append(it)
    return res


def _interleave(groups):
    its = [iter(g) for g in groups if g]
    res = []
    while its:
        nxt = []
        for it in its:
            try:
                res.append(next(it))
                nxt.append(it)
            except StopIteration:
                pass
        its = nxt
    return res


def _atoms(v, out):
    if isinstance(v, (list, tuple)):
        for x in v:
            _atoms(x, out)
    else:
        out.append(v)


def _pool_same(x, pool):
    same = []
    other = []
    for p in pool:
        if _is_int(x) and _is_int(p):
            same.append(p)
        elif isinstance(x, str) and isinstance(p, str):
            same.append(p)
        elif isinstance(x, bool) and isinstance(p, bool):
            same.append(p)
        else:
            other.append(p)
    return same, other


def _int_muts(x, pool):
    c = [x + 1, x - 1, 0, -1, 1, -x, x * 2, x + 2, x - 2, x + 5, x - 5,
         x + 10, x - 10, x // 2, x * 10, x + 3, x + 7, x + 100, x - 100,
         x + 0.5, x - 0.5, None, str(x), True, False, [x],
         x + 1000, 10 ** 6, -(10 ** 6), 2 ** 31, 2 ** 63,
         99, 100, 101, 23, 24, 25, 59, 60, 61, 12, 13, 1440, 7, 8, 9, 11,
         x + 4, x + 6, x + 8, x + 9, x - 3, x - 4, x + 50, x - 50, x * 3,
         x * 100, (x // 10) * 10 + 5, (x // 10) * 10, x + 11, x + 15]
    same, other = _pool_same(x, pool)
    pc = []
    for p in same:
        pc += [p, p + 1, p - 1]
    return [c, pc + other[:10]]


def _float_muts(x, pool):
    c = [x + 1, x - 1, 0.0, -1.0, -x, x * 2, x + 0.5, x - 0.5, x + 0.01,
         x - 0.01, int(x), int(x) + 1, None, str(x), x * 10, x / 2, 1e9]
    return [c, list(pool[:20])]


def _digit_muts(s):
    res = []
    runs = list(re.finditer(r'\d+', s))[:6]
    for m in runs:
        a, b = m.span()
        d = m.group()
        n = int(d)
        reps = [str(n + 1).zfill(len(d)),
                str(n - 1).zfill(len(d)) if n > 0 else '9' * len(d),
                '0' * len(d), '9' * len(d), str(n),
                d.zfill(len(d) + 1), str(n + 10).zfill(len(d)),
                '99', '24', '25', '60', '61', '13', '32', '00', '-' + d,
                str(n * 2).zfill(len(d)), '', d + '0', '30', '15', '45',
                str(n + 2).zfill(len(d)), str(n + 5).zfill(len(d))]
        for r in reps:
            res.append(s[:a] + r + s[b:])
    if len(runs) >= 2:
        a1, b1 = runs[0].span()
        a2, b2 = runs[1].span()
        g1 = runs[0].group()
        g2 = runs[1].group()
        res.append(s[:a1] + g2 + s[b1:a2] + g1 + s[b2:])
    if s.strip().lstrip('-').isdigit():
        try:
            n = int(s.strip())
            res += [n, n + 1, n - 1, str(n + 1), str(n - 1)]
        except Exception:
            pass
    return res


def _str_muts(s, pool):
    basic = ['', s + ' ', ' ' + s, s.upper(), s.lower(), s.title(),
             s.swapcase(), s[::-1], s + 'x', 'x' + s, s + s, None, 0,
             s.strip(), s.replace(' ', ''), s + '\n', s + '_', s + '1',
             s + '的', s + '?', 'X', ' ', 'None', [s], 1]
    if s:
        basic += [s[:-1], s[1:], s[0], s[-1], s[:len(s) // 2],
                  s[len(s) // 2:], s[0] + s]
    digits = _digit_muts(s)
    seps = []
    chars = [ch for ch in dict.fromkeys(s) if not ch.isalnum()][:5]
    for ch in chars:
        seps.append(s.replace(ch, ''))
        for r in ('-', '/', ':', '_', ' ', '.', ','):
            if r != ch:
                seps.append(s.replace(ch, r))
        seps.append(s.replace(ch, ch + ch))
    charm = []
    n = len(s)
    for i in range(min(n, 10)):
        charm.append(s[:i] + s[i + 1:])
        if i + 1 < n:
            charm.append(s[:i] + s[i + 1] + s[i] + s[i + 2:])
        try:
            charm.append(s[:i] + chr(ord(s[i]) + 1) + s[i + 1:])
        except Exception:
            pass
        charm.append(s[:i] + s[i] + s[i:])
        charm.append(s[:i] + 'X' + s[i + 1:])
    same, other = _pool_same(s, pool)
    pc = []
    for p in same:
        pc.append(p)
        if p:
            pc.append(p + s)
            pc.append(s + p)
    return [basic, digits, seps, charm, pc + other[:10]]


def _set(v, path, new):
    if not path:
        return new
    i = path[0]
    items = list(v)
    items[i] = _set(items[i], path[1:], new)
    if isinstance(v, tuple):
        return tuple(items)
    return items


def _paths(v, prefix, out):
    if isinstance(v, (list, tuple)):
        for i, x in enumerate(v):
            _paths(x, prefix + (i,), out)
    else:
        out.append((prefix, v))


def _map_atoms(v, f):
    if isinstance(v, (list, tuple)):
        items = [_map_atoms(x, f) for x in v]
        if isinstance(v, tuple):
            return tuple(items)
        return items
    return f(v)


def _global_ops(value):
    paths = []
    _paths(value, (), paths)
    paths = paths[:40]
    swaps = []
    transfers = []
    copies = []
    for a in range(len(paths)):
        for b in range(len(paths)):
            if a == b:
                continue
            pa, va = paths[a]
            pb, vb = paths[b]
            try:
                differ = _key(va) != _key(vb)
            except Exception:
                differ = True
            if a < b and differ:
                swaps.append(_set(_set(value, pa, vb), pb, va))
            if differ:
                copies.append(_set(value, pa, vb))
            if _is_int(va) and _is_int(vb):
                transfers.append(_set(_set(value, pa, va + 1), pb, vb - 1))
                if a < b:
                    transfers.append(_set(_set(value, pa, va + vb), pb, 0))
                    transfers.append(_set(_set(value, pa, va + 10), pb, vb - 10))
    def fi(d):
        return lambda x: x + d if _is_int(x) else x
    uniform = [
        _map_atoms(value, fi(1)), _map_atoms(value, fi(-1)),
        _map_atoms(value, lambda x: x * 2 if _is_int(x) else x),
        _map_atoms(value, lambda x: 0 if _is_int(x) else x),
        _map_atoms(value, lambda x: -x if _is_int(x) else x),
        _map_atoms(value, lambda x: x.upper() if isinstance(x, str) else x),
        _map_atoms(value, lambda x: '' if isinstance(x, str) else x),
        _map_atoms(value, lambda x: (not x) if isinstance(x, bool) else x),
        _map_atoms(value, lambda x: None),
        _map_atoms(value, fi(10)), _map_atoms(value, fi(-10)),
        _map_atoms(value, lambda x: str(x) if _is_int(x) else x),
    ]
    return [swaps, transfers, copies, uniform]


def _seq_muts(v, depth, pool):
    T = tuple if isinstance(v, tuple) else list
    n = len(v)
    items = list(v)
    st = [T(), (list(v) if isinstance(v, tuple) else tuple(v)), T(items[::-1]),
          None, [v], T(items + items)]
    for rev in (False, True):
        try:
            st.append(T(sorted(items, reverse=rev)))
        except Exception:
            pass
    if n:
        st += [T(items[1:] + items[:1]), T(items[-1:] + items[:-1]),
               T(items + [items[-1]]), T([items[0]] + items),
               T(items + [items[0]]), T([items[0]]), T(items[:n // 2] if n > 1 else [])]
        if n > 1:
            st.append(T([items[-1]] + items[1:-1] + [items[0]]))
    st += [T(items + [None]), T(items + [0]), T(items + ['']), T(items + [[]])]
    dedup = []
    for x in items:
        if all(_key(x) != _key(y) for y in dedup):
            dedup.append(x)
    st.append(T(dedup))
    flat = []
    nested = False
    for x in items:
        if isinstance(x, (list, tuple)):
            nested = True
            flat.extend(x)
        else:
            flat.append(x)
    if nested:
        st.append(T(flat))
    drops = []
    dups = []
    swaps = []
    for i in range(n):
        drops.append(T(items[:i] + items[i + 1:]))
        dups.append(T(items[:i + 1] + [items[i]] + items[i + 1:]))
        if i + 1 < n:
            s2 = items[:]
            s2[i], s2[i + 1] = s2[i + 1], s2[i]
            swaps.append(T(s2))
    rowcopy = []
    for i in range(min(n, 15)):
        for j in range(min(n, 15)):
            if i != j:
                c = items[:]
                c[i] = items[j]
                rowcopy.append(T(c))
    cap = 80 if depth == 0 else (30 if depth == 1 else 12)
    elem_groups = []
    for i in range(n):
        em = _interleave(_muts(items[i], depth + 1, pool))[:cap]
        g = []
        for m in em:
            c = items[:]
            c[i] = m
            g.append(T(c))
        elem_groups.append(g)
    elems = _interleave(elem_groups)
    return [st, drops, dups, swaps, rowcopy, elems]


def _muts(v, depth, pool):
    if depth > 4:
        return [[None, 0, '']]
    if v is None:
        return [[0, '', False, [], (), 'None', 'null', 1, -1, '0', True], list(pool[:20])]
    if isinstance(v, bool):
        return [[not v, None, str(v), str(v).lower(), int(not v), 0, 1, '',
                 'yes', 'no', [v], (not v,)], list(pool[:10])]
    if _is_int(v):
        return _int_muts(v, pool)
    if isinstance(v, float):
        return _float_muts(v, pool)
    if isinstance(v, str):
        return _str_muts(v, pool)
    if isinstance(v, (list, tuple)):
        return _seq_muts(v, depth, pool)
    return [[None, 0, '', [], str(v)]]


def propose_alternatives(value) -> list:
    pool = []
    try:
        _atoms(value, pool)
    except Exception:
        pool = []
    pool = _uniq(pool)[:30]
    try:
        groups = _muts(value, 0, pool)
    except Exception:
        groups = [[None, 0, '', [], ()]]
    if isinstance(value, (list, tuple)):
        try:
            groups = groups + _global_ops(value)
        except Exception:
            pass
    cands = _interleave(groups)
    out = []
    seen = set()
    for c in cands:
        if len(out) >= _LIMIT:
            break
        try:
            if c == value:
                continue
        except Exception:
            continue
        try:
            k = _key(c)
        except Exception:
            continue
        if k in seen:
            continue
        seen.add(k)
        out.append(c)
    return out
```

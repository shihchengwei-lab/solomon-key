```python
import re

_LIMIT = 500
_CN = '〇一二三四五六七八九'
_SEPS = [' ', '', '-', ':', ',', '/', '.', '_', '，', '、', '：', '|', ';', '~', '\t', '  ']


def _cn(v):
    if v < 0:
        return '負' + _cn(-v)
    if v < 10:
        return _CN[v]
    if v < 20:
        return '十' + (_CN[v % 10] if v % 10 else '')
    if v < 100:
        return _CN[v // 10] + '十' + (_CN[v % 10] if v % 10 else '')
    return ''.join(_CN[int(ch)] for ch in str(v))


def _uniq(cands, ref, cap):
    out = []
    seen = {}
    for p in cands:
        if len(out) >= cap:
            break
        try:
            if p == ref:
                continue
            k = repr(p)
        except Exception:
            continue
        if k in seen:
            continue
        seen[k] = 1
        out.append(p)
    return out


def _interleave(buckets):
    res = []
    idx = [0] * len(buckets)
    active = True
    while active:
        active = False
        for b in range(len(buckets)):
            if idx[b] < len(buckets[b]):
                res.append(buckets[b][idx[b]])
                idx[b] += 1
                active = True
    return res


def _int_alts(n):
    c = [n + 1, n - 1, 0, -n, n + 2, n - 2, -1, 1, n * 2, n // 2,
         n + 10, n - 10, n * 10, n + 100, n - 100, -n - 1, n + 3, n - 3,
         n + 5, n - 5, n * 3, n // 10, n + 1000, n - 1000, 10 ** 9, -(10 ** 9),
         n + 0.5, n - 0.5, str(n), None, True, False, [n], 2, 100,
         n + 4, n + 6, n + 7, n + 8, n + 9, n + 12, n + 50, n - 50,
         n * 100, n + 0.1, float(n) + 1.0, (n,), -2, 3, 1000, 10 ** 6]
    for d in range(-12, 13):
        c.append(n + d)
    return c


def _float_alts(f):
    c = []
    try:
        c = [f + 1, f - 1, f + 0.5, f - 0.5, -f, 0.0, f * 2, f + 0.01, f - 0.01,
             f + 0.1, f - 0.1, f / 2, f * 10, f + 100]
        c.append(int(f))
        c.append(round(f))
        c.append(round(f, 1))
        c.append(round(f, 2) + 0.001)
    except Exception:
        pass
    c += [str(f), None, 0, 1, -1.0]
    return c


def _str_alts(s):
    c = []
    A = c.append
    runs = list(re.finditer(r'\d+', s))[:6]
    for m in runs:
        a, b = m.span()
        t = m.group()
        try:
            v = int(t)
        except Exception:
            continue
        w = len(t)
        pre, post = s[:a], s[b:]
        for nv in (v + 1, v - 1, 0, v + 10, v * 10, v + 100, v + 2, v + 1000):
            if nv >= 0:
                A(pre + str(nv).zfill(w) + post)
        A(pre + str(v) + post)
        A(pre + '0' + t + post)
        if w > 1 and t[0] == '0':
            A(pre + t[1:] + post)
        A(pre + str(v).rjust(w) + post)
        A(pre + str(v + 1) + post)
        A(pre + '-' + t + post)
        A(pre + ''.join(chr(0xFF10 + int(ch)) for ch in t) + post)
        A(pre + _cn(v) + post)
        A(pre + post)
        A(pre + t + '.0' + post)
        A(pre + ' ' + t + post)
        A(pre + t + ' ' + post)
        A(pre + str(v).zfill(w + 2) + post)
    # CJK numerals -> digits
    cnt = 0
    conv = []
    for i, ch in enumerate(s):
        if ch in _CN or ch == '十':
            d = '10' if ch == '十' else str(_CN.index(ch))
            conv.append(d)
            if cnt < 3:
                A(s[:i] + d + s[i + 1:])
                cnt += 1
        else:
            conv.append(ch)
    if cnt:
        A(''.join(conv))
    A('')
    A(s.strip())
    A(' ' + s)
    A(s + ' ')
    A(' '.join(s.split()))
    A(s.replace(' ', ''))
    A(s.upper())
    A(s.lower())
    A(s.swapcase())
    A(s.title())
    A(s[:-1])
    A(s[1:])
    A(s + s[-1:])
    A(s[:1] + s)
    A(s[::-1])
    A(s + s)
    A(s + '0')
    A('0' + s)
    A(s + '\n')
    A('\u3000' + s)
    # separators
    chars = []
    for ch in s:
        if not ch.isalnum() and ch not in chars:
            chars.append(ch)
    for ch in chars[:5]:
        for r in _SEPS:
            if r != ch:
                A(s.replace(ch, r))
                if s.count(ch) > 1:
                    A(s.replace(ch, r, 1))
    L = len(s)
    for i in range(min(L, 30)):
        try:
            A(s[:i] + chr(ord(s[i]) + 1) + s[i + 1:])
        except Exception:
            pass
    for i in range(min(L, 40)):
        A(s[:i] + s[i + 1:])
    for i in range(min(L, 20)):
        A(s[:i + 1] + s[i] + s[i + 1:])
    for i in range(min(L - 1, 20)):
        A(s[:i] + s[i + 1] + s[i] + s[i + 2:])
    for i in range(1, min(L, 20)):
        A(s[:i] + ' ' + s[i:])
    A(None)
    A(0)
    A([s])
    try:
        A(int(s.strip()))
    except Exception:
        pass
    try:
        A(float(s.strip()))
    except Exception:
        pass
    return c


def _mono(L):
    if len(L) < 2:
        return None
    try:
        if all(L[i] == L[i + 1] for i in range(len(L) - 1)):
            return None
        if all(L[i] <= L[i + 1] for i in range(len(L) - 1)):
            return 'asc'
        if all(L[i] >= L[i + 1] for i in range(len(L) - 1)):
            return 'desc'
    except Exception:
        return None
    return None


def _seq_alts(seq, depth, cap):
    is_t = isinstance(seq, tuple)
    mk = tuple if is_t else list
    L = list(seq)
    n = len(L)
    direction = _mono(L)

    def fix(x):
        if direction is None:
            return None
        try:
            return sorted(x, reverse=(direction == 'desc'))
        except Exception:
            return None

    def addf(bucket, x):
        bucket.append(mk(x))
        f = fix(x)
        if f is not None:
            bucket.append(mk(f))

    struct = []
    S = struct.append
    if n == 1:
        S(L[0])
    S(mk([]))
    for i in range(n):
        S(mk(L[:i] + L[i + 1:]))
    if n >= 2:
        S(mk(L[::-1]))
    for i in range(n - 1):
        x = L[:]
        x[i], x[i + 1] = x[i + 1], x[i]
        S(mk(x))
    try:
        S(mk(sorted(L)))
        S(mk(sorted(L, reverse=True)))
    except Exception:
        pass
    for i in range(n):
        S(mk(L[:i + 1] + [L[i]] + L[i + 1:]))
    S(list(L) if is_t else tuple(L))
    S(mk([mk(L)]))
    if n >= 2:
        S(mk(L[1:] + L[:1]))
        S(mk(L[-1:] + L[:-1]))
        S(mk(L[:1]))
        S(mk(L[-1:]))
        S(mk(L[:n // 2]))
        S(mk(L[n // 2:]))
        x = L[:]
        x[0], x[-1] = x[-1], x[0]
        S(mk(x))
    S(mk(L + L))
    seen = {}
    dd = []
    for e in L:
        k = repr(e)
        if k not in seen:
            seen[k] = 1
            dd.append(e)
    S(mk(dd))
    flat = []
    nested = False
    for e in L:
        if isinstance(e, (list, tuple)):
            nested = True
            flat.extend(e)
        else:
            flat.append(e)
    if nested:
        S(mk(flat))
        S(mk([list(e) if isinstance(e, tuple) else (tuple(e) if isinstance(e, list) else e) for e in L]))
    S(mk(L + [None]))
    S(mk([None] + L))
    S(mk(L + [0]))
    S(mk(L + ['']))
    S(mk([None] * n))
    S(None)
    for i in range(n):
        x = L[:]
        x[i] = None
        S(mk(x))

    special = []
    ints = n > 0 and all(isinstance(e, int) and not isinstance(e, bool) for e in L)
    strs = n > 0 and all(isinstance(e, str) for e in L)
    if ints:
        for i in range(n):
            v = L[i]
            for a, b in ((v - 1, 1), (1, v - 1), (v // 2, v - v // 2), (v, 0), (0, v)):
                addf(special, L[:i] + [a, b] + L[i + 1:])
        for i in range(n - 1):
            addf(special, L[:i] + [L[i] + L[i + 1]] + L[i + 2:])
        pairs = [(i, j) for i in range(n) for j in range(n) if i != j]
        for (i, j) in pairs[:120]:
            x = L[:]
            x[i] += 1
            x[j] -= 1
            addf(special, x)
        for (i, j) in pairs[:60]:
            x = L[:]
            x[j] += x[i]
            x[i] = 0
            addf(special, x)
        for (i, j) in pairs[:60]:
            x = L[:]
            d = x[i] + 1
            x[i] -= d
            x[j] += d
            addf(special, x)
        for (i, j) in pairs[:60]:
            x = L[:]
            x[i] += 2
            x[j] -= 2
            addf(special, x)
        special.append(mk([e + 1 for e in L]))
        special.append(mk([e - 1 for e in L]))
        special.append(mk([e * 2 for e in L]))
        special.append(mk([-e for e in L]))
        special.append(mk([0] * n))
        special.append(mk([sum(L)] + [0] * (n - 1)))
        special.append(mk([0] * (n - 1) + [sum(L)]))
        addf(special, L + [0])
        addf(special, [0] + L)
        addf(special, L + [-1])
        addf(special, L[:n // 2] + [0] + L[n // 2:])
        tot = sum(L)
        if n:
            q, r = divmod(tot, n)
            special.append(mk([q + (1 if i < r else 0) for i in range(n)]))
            special.append(mk([q + (1 if i >= n - r else 0) for i in range(n)]))
            special.append(mk([q] * n))
    if strs:
        for i in range(n - 1):
            for j in ('', ' ', '、', ','):
                special.append(mk(L[:i] + [L[i] + j + L[i + 1]] + L[i + 2:]))
        for i in range(n):
            e = L[i]
            m = re.search(r'[\s,，、;；/|]+', e)
            if m:
                special.append(mk(L[:i] + [e[:m.start()], e[m.end():]] + L[i + 1:]))
                special.append(mk(L[:i] + [e[:m.start()], e[m.start():]] + L[i + 1:]))
            if len(e) >= 2:
                h = len(e) // 2
                special.append(mk(L[:i] + [e[:h], e[h:]] + L[i + 1:]))
        special.append(mk([e.strip() for e in L]))
        special.append(mk([' ' + e for e in L]))
        special.append(mk([e + ' ' for e in L]))
        special.append(mk([e.upper() for e in L]))
        special.append(mk([e.lower() for e in L]))
        special.append(mk(L + ['']))
        special.append(mk([''] + L))
        special.append(mk(L + [' ']))
        special.append(mk(L + [L[0] + L[0]]))
        special.append(mk(L + ['X']))
        special.append(mk([''.join(L)]))
        special.append(mk([' '.join(L)]))
        special.append(''.join(L))
        special.append('、'.join(L))

    inner_cap = 40 if depth == 0 else 18
    if depth >= 3:
        inner_cap = 8
    e_alts = [_alts(e, depth + 1, inner_cap) for e in L]
    elem = []
    mx = max([len(a) for a in e_alts] + [0])
    for k in range(mx):
        for i in range(n):
            if k < len(e_alts[i]):
                x = L[:]
                x[i] = e_alts[i][k]
                addf(elem, x)
    same = []
    for k in range(min(mx, 40)):
        x = []
        changed = 0
        for i in range(n):
            if k < len(e_alts[i]):
                x.append(e_alts[i][k])
                changed += 1
            else:
                x.append(L[i])
        if changed >= 2:
            addf(same, x)

    return _uniq(_interleave([struct, special, elem, same]), seq, cap)


def _alts(v, depth, cap):
    try:
        if isinstance(v, bool):
            c = [not v, None, 0 if v else 1, 2, -1, str(v), str(v).lower(), [v], int(not v)]
        elif isinstance(v, int):
            c = _int_alts(v)
        elif isinstance(v, float):
            c = _float_alts(v)
        elif isinstance(v, str):
            c = _str_alts(v)
        elif v is None:
            c = [0, '', [], (), False, 'None', -1, 1, [None], 'null', True]
        elif isinstance(v, (list, tuple)):
            return _seq_alts(v, depth, cap)
        else:
            c = [None, 0, '', [], str(v)]
        return _uniq(c, v, cap)
    except Exception:
        return _uniq([None, 0, '', [], -1, 'x'], v, cap)


def propose_alternatives(value) -> list:
    try:
        res = _alts(value, 0, _LIMIT)
    except Exception:
        res = _uniq([None, 0, '', [], -1, 'x'], value, _LIMIT)
    out = []
    for p in res:
        try:
            if p != value:
                out.append(p)
        except Exception:
            continue
        if len(out) >= _LIMIT:
            break
    return out
```

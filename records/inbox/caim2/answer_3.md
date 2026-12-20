```python
import re

_MAX = 500


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _rebuild(proto, items):
    if isinstance(proto, tuple):
        return tuple(items)
    return list(items)


def _other_seq(proto, items):
    if isinstance(proto, tuple):
        return list(items)
    return tuple(items)


def _gen_int(v):
    yield v + 1
    yield v - 1
    if v != 0:
        yield -v
    yield 0
    yield v + 2
    yield v - 2
    yield v * 2
    yield v // 2
    yield v + 10
    yield v - 10
    yield v * 10
    yield v + 100
    yield v - 100
    yield -1
    yield 1
    yield -10
    yield -100
    yield -v - 10
    yield v + 1000
    yield 10 ** 9
    yield -(10 ** 9)
    yield v + 3
    yield v + 5
    yield v - 5
    yield v + 7
    yield v + 20
    yield v + 50
    yield v - 50
    yield v * 3
    yield v * 100
    yield 2
    yield 3
    yield 5
    yield 10
    yield 100
    yield 10 ** 18
    yield v + 0.5
    yield v - 0.5
    yield str(v)
    yield None
    yield True
    yield False
    yield [v]
    yield (v,)
    yield ''


def _gen_float(v):
    yield v + 1
    yield v - 1
    if v != 0:
        yield -v
    yield 0.0
    yield v + 0.5
    yield v - 0.5
    yield v + 0.01
    yield v - 0.01
    yield v + 1e-9
    yield v - 1e-9
    yield v * 2
    yield v / 2
    yield v + 10
    yield v - 10
    yield v + 100
    yield -1.0
    try:
        yield int(v) + 1
        yield int(v)
        yield round(v, 1)
        yield round(v)
    except Exception:
        pass
    yield v * 10
    yield 1e9
    yield -1e9
    yield str(v)
    yield None
    yield True
    yield False
    yield [v]
    yield float('inf')
    yield float('-inf')
    yield float('nan')


def _gen_bool(v):
    yield (not v)
    yield None
    yield int(not v)
    yield 2
    yield -1
    yield str(v)
    yield str(not v)
    yield ''
    yield 'yes'
    yield 'no'
    yield [v]
    yield (v,)
    yield 0 if v else 1


def _gen_none():
    yield 0
    yield ''
    yield False
    yield []
    yield ()
    yield 'None'
    yield 'null'
    yield -1
    yield 1
    yield True
    yield [None]
    yield (None,)
    yield ' '


def _gen_str(s):
    yield ''
    if s:
        yield s[:-1]
        yield s[1:]
    yield s + ' '
    yield ' ' + s
    t = s.strip()
    if re.fullmatch(r'-?\d+', t or 'x'):
        iv = int(t)
        yield str(iv + 1)
        yield str(iv - 1)
        yield iv
        yield str(-iv)
        yield str(iv * 2)
        yield str(iv + 10)
        yield '0'
        yield str(iv) + '.0'
    m = re.fullmatch(r'(\d{1,2}):(\d{2})', s)
    if m:
        h = int(m.group(1))
        mi = int(m.group(2))
        w = len(m.group(1))

        def fmt(hh, mm):
            return str(hh).zfill(w) + ':' + str(mm).zfill(2)

        yield fmt(h, mi + 1)
        if mi > 0:
            yield fmt(h, mi - 1)
        else:
            yield fmt(h - 1 if h > 0 else 23, 59)
        yield fmt(h + 1, mi)
        if h > 0:
            yield fmt(h - 1, mi)
        yield fmt(h, (mi + 30) % 60)
        yield fmt(h, (mi + 15) % 60)
        yield fmt((h + 2) % 24, mi)
        yield fmt((h + 12) % 24, mi)
        yield str(h) + ':' + str(mi).zfill(2)
        yield str(h).zfill(2) + ':' + str(mi).zfill(2)
        yield fmt(24, mi)
        yield fmt(25, mi)
        yield fmt(h, 60)
        yield fmt(h, 99)
        yield fmt(0, 0)
        yield fmt(23, 59)
        yield str(h).zfill(2) + str(mi).zfill(2)
        yield s.replace(':', '.')
        yield s.replace(':', '\uff1a')
        yield h
        yield h * 60 + mi
    digit_pos = [i for i, ch in enumerate(s) if ch.isdigit() and ch in '0123456789']
    for i in digit_pos[:12]:
        d = int(s[i])
        yield s[:i] + str((d + 1) % 10) + s[i + 1:]
        yield s[:i] + str((d - 1) % 10) + s[i + 1:]
    yield s.upper()
    yield s.lower()
    yield s.swapcase()
    yield s.title()
    if t != s:
        yield t
    yield s + s
    yield s[::-1]
    yield s + 'x'
    yield 'x' + s
    yield 'x'
    yield ' '
    yield s.replace(' ', '')
    yield s.replace(' ', '  ')
    yield s + '\n'
    yield s + '0'
    yield '0' + s
    for i in range(min(len(s), 12)):
        yield s[:i] + s[i + 1:]
    for i in range(min(len(s), 8)):
        yield s[:i] + s[i] + s[i:]
    for i in range(min(len(s), 8)):
        yield s[:i] + '?' + s[i + 1:]
    yield None
    yield 0
    yield [s]
    yield (s,)
    yield 'None'
    yield s * 3
    yield s + '_'


def _pairs(idx, cap):
    pairs = []
    m = len(idx)
    for d in range(1, m):
        for a in range(m - d):
            pairs.append((idx[a], idx[a + d]))
            pairs.append((idx[a + d], idx[a]))
            if len(pairs) >= cap:
                return pairs
    return pairs


def _gen_seq(v, depth):
    L = list(v)
    n = len(L)

    def R(items):
        return _rebuild(v, items)

    yield R([])
    if n:
        yield R(L[:-1])
        yield R(L[1:])
    yield _other_seq(v, L)
    yield R(L[::-1])
    try:
        yield R(sorted(L))
    except Exception:
        pass
    try:
        yield R(sorted(L, reverse=True))
    except Exception:
        pass
    if n:
        yield R(L + [L[-1]])
        yield R([L[0]] + L)
    yield R(L + [0])
    yield R([0] + L)
    yield R(L + [None])
    if n:
        yield R(L + L)
    yield None
    if n:
        yield L[0]
    if depth >= 3:
        return

    lim = min(n, 60)
    for i in range(lim):
        yield R(L[:i] + L[i + 1:])
    for i in range(min(n - 1, 60)):
        M = L[:]
        M[i], M[i + 1] = M[i + 1], M[i]
        yield R(M)
    for i in range(lim):
        yield R(L[:i + 1] + [L[i]] + L[i + 1:])

    idx = [i for i in range(n) if _is_num(L[i])][:100]
    pairs = _pairs(idx, 80)
    for (i, j) in pairs[:40]:
        M = L[:]
        M[i] = M[i] + 1
        M[j] = M[j] - 1
        yield R(M)
    if len(idx) >= 2:
        try:
            total = sum(L[i] for i in idx)
            M = L[:]
            for i in idx:
                M[i] = 0
            M[idx[0]] = total
            yield R(M)
            M = L[:]
            for i in idx:
                M[i] = 0
            M[idx[-1]] = total
            yield R(M)
            M = L[:]
            if all(_is_int(L[i]) for i in idx):
                q, r = divmod(total, len(idx))
                for c, i in enumerate(idx):
                    M[i] = q + (1 if c < r else 0)
            else:
                for i in idx:
                    M[i] = total / len(idx)
            yield R(M)
        except Exception:
            pass
    if idx:
        M = L[:]
        for i in idx:
            M[i] = M[i] + 1
        yield R(M)
        M = L[:]
        for i in idx:
            M[i] = M[i] - 1
        yield R(M)
        M = L[:]
        for i in idx:
            M[i] = 0
        yield R(M)
        M = L[:]
        for i in idx:
            M[i] = -M[i]
        yield R(M)
        M = L[:]
        for i in idx:
            M[i] = M[i] * 2
        yield R(M)

    if depth == 0:
        k = max(6, min(60, 360 // max(n, 1)))
    else:
        k = max(3, min(20, 40 // max(n, 1)))
    alts = []
    for i in range(min(n, 100)):
        try:
            alts.append(_props(L[i], k, depth + 1))
        except Exception:
            alts.append([])
    for r in range(k):
        for i in range(len(alts)):
            if r < len(alts[i]):
                M = L[:]
                M[i] = alts[i][r]
                yield R(M)

    for (i, j) in pairs:
        M = L[:]
        M[i] = M[i] + M[j]
        M[j] = 0
        yield R(M)
    for (i, j) in pairs:
        M = L[:]
        M[i] = M[i] + M[j] + 1
        M[j] = -1
        yield R(M)
    for (i, j) in pairs[40:]:
        M = L[:]
        M[i] = M[i] + 1
        M[j] = M[j] - 1
        yield R(M)

    c = min(n, 30)
    for i in range(c):
        for j in range(c):
            if i != j:
                M = L[:]
                M[i] = L[j]
                yield R(M)
    for i in range(c):
        for j in range(i + 2, c):
            M = L[:]
            M[i], M[j] = M[j], M[i]
            yield R(M)
    if n >= 2:
        yield R(L[1:] + L[:1])
        yield R(L[-1:] + L[:-1])
        yield R(L[:n // 2])
    yield [R(L)]
    yield str(L)


def _gen(v, depth):
    if v is None:
        return _gen_none()
    if isinstance(v, bool):
        return _gen_bool(v)
    if isinstance(v, int):
        return _gen_int(v)
    if isinstance(v, float):
        return _gen_float(v)
    if isinstance(v, str):
        return _gen_str(v)
    if isinstance(v, (list, tuple)):
        return _gen_seq(v, depth)
    return iter([None, 0, '', [], -1, 1])


def _props(v, limit, depth):
    out = []
    seen = set()
    tries = 0
    max_tries = limit * 30 + 200
    for c in _gen(v, depth):
        tries += 1
        if tries > max_tries:
            break
        try:
            if c == v:
                continue
        except Exception:
            continue
        try:
            key = repr(c)
        except Exception:
            continue
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
        if len(out) >= limit:
            break
    return out


def propose_alternatives(value) -> list:
    try:
        res = _props(value, _MAX, 0)
    except Exception:
        res = []
    final = []
    for c in res:
        try:
            if c == value:
                continue
        except Exception:
            continue
        final.append(c)
        if len(final) >= _MAX:
            break
    return final
```

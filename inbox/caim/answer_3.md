```python
import math
import re

_LIMIT = 500
_TIME_RE = re.compile(r'(?<![0-9])([0-9]{1,2}):([0-9]{2})(?![0-9])')
_NUM_RE = re.compile(r'[0-9]+')
_TIME_DELTAS = (1, -1, 30, -30, 60, -60, 15, -15, 5, -5, 10, -10, 120, -120,
                180, -180, 240, -240, 360, -360, 720, -720, 1440)
_MAP_DELTAS = (1, -1, 2, -2, 5, -5, 10, -10, 15, -15, 30, -30, 60, -60,
               100, -100, 120, -120, 1000, -1000, 1440)


def _ident(x):
    return x


def _isnum(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _isseq(x):
    return isinstance(x, (list, tuple))


def _rebuild(orig, items):
    return list(items) if isinstance(orig, list) else tuple(items)


def _get(v, path):
    for i in path:
        v = v[i]
    return v


def _set(v, path, new):
    if not path:
        return new
    items = list(v)
    items[path[0]] = _set(items[path[0]], path[1:], new)
    return _rebuild(v, items)


def _walk(v, path, nums, strs, others, seqs, depth=0):
    if _isseq(v):
        seqs.append(path)
        if depth < 8:
            for i, e in enumerate(v):
                _walk(e, path + (i,), nums, strs, others, seqs, depth + 1)
    elif _isnum(v):
        nums.append(path)
    elif isinstance(v, str):
        strs.append(path)
    else:
        others.append(path)


def _map(v, fn, fs):
    if _isseq(v):
        return _rebuild(v, [_map(e, fn, fs) for e in v])
    if _isnum(v):
        return fn(v)
    if isinstance(v, str):
        return fs(v)
    return v


def _shift_times(s, delta, which=None, wrap=False):
    cnt = [0]

    def rep(m):
        k = cnt[0]
        cnt[0] += 1
        if which is not None and k != which:
            return m.group(0)
        t = int(m.group(1)) * 60 + int(m.group(2)) + delta
        if wrap:
            t %= 1440
        if t < 0:
            return m.group(0)
        h, mi = divmod(t, 60)
        return str(h).zfill(len(m.group(1))) + ':' + str(mi).zfill(2)

    return _TIME_RE.sub(rep, s)


def _shift_nums(s, delta, which=None):
    cnt = [0]

    def rep(m):
        k = cnt[0]
        cnt[0] += 1
        if which is not None and k != which:
            return m.group(0)
        n = int(m.group(0)) + delta
        if n < 0:
            return m.group(0)
        return str(n).zfill(len(m.group(0)))

    return _NUM_RE.sub(rep, s)


def _shift_str(s, delta):
    if _TIME_RE.search(s):
        return _shift_times(s, delta)
    if _NUM_RE.search(s):
        return _shift_nums(s, delta)
    return s


def _num_alts(x):
    if isinstance(x, float):
        if x != x or math.isinf(x):
            return [0.0, 0, 1.0, -1.0, None, str(x), 1e9]
        out = [x + 1, x - 1, 0.0, -x, x + 0.5, x - 0.5, x * 2, x / 2,
               x + 0.01, x - 0.01, x + 0.1, x - 0.1, None, str(x),
               x + 10, x - 10, x + 100, x - 100, -1.0, 1.0,
               x * 10, x / 10, float('inf'), float('-inf'), float('nan'), [x]]
        try:
            out += [float(math.floor(x)), float(math.ceil(x)), int(x), int(x) + 1,
                    round(x, 1), round(x, 2)]
        except Exception:
            pass
        return out
    out = [x + 1, x - 1, 0, -x, x + 2, x - 2, x * 2, x // 2, -1, 1, None,
           str(x), x + 0.5, x - 0.5, x + 10, x - 10, x + 5, x - 5,
           True, False, x + 100, x - 100]
    for k in range(3, 31):
        out.append(x + k)
        out.append(x - k)
    for k in (40, 45, 50, 60, 75, 90, 99, 120, 150, 200, 250, 300, 360, 500,
              1000, 1440, 10000):
        out.append(x + k)
        out.append(x - k)
    out += [x * 3, x * 4, x * 5, x * 10, x * 100, x // 3, x // 4, x // 5,
            x // 10, x // 100, x * x, -x - 1, -x + 1, abs(x) + 1,
            (x // 10) * 10, -(-x // 10) * 10, (x // 5) * 5, -(-x // 5) * 5,
            (x // 100) * 100, -(-x // 100) * 100, (x // 1000) * 1000,
            x % 10, x % 100, x * 2 + 1, x * 2 - 1]
    try:
        out += [int(x * 1.1), int(x * 0.9), int(math.ceil(x * 1.1)),
                int(x * 1.5), int(x * 0.5 + 0.5), float(x) + 0.1, x * 1.5]
    except Exception:
        pass
    out += [9, 10, 11, 99, 100, 101, 999, 1000, 1001, 9999, 10000, 99999,
            100000, 10 ** 6, 10 ** 9, -10 ** 9, 2 ** 31 - 1, 2 ** 31, 2 ** 63,
            255, 256, 1439, 1440, 59, 60, 23, 24, 7, 12, 30, 31, 365, 2, 3, 5,
            -2, -100]
    out += [[x], (x,), float('inf'), float('-inf'), float('nan'),
            str(x) + '0', '']
    return out


def _str_alts(s):
    out = []
    tms = list(_TIME_RE.finditer(s))
    nt = len(tms)
    if nt:
        for d in _TIME_DELTAS:
            out.append(_shift_times(s, d))
            if nt > 1:
                for w in range(min(nt, 4)):
                    out.append(_shift_times(s, d, w))
        for d in (60, -60, 720):
            out.append(_shift_times(s, d, None, True))
        if nt > 1:
            rev = [m.group(0) for m in tms][::-1]
            it = iter(rev)
            out.append(_TIME_RE.sub(lambda m: next(it), s))
            first = tms[0].group(0)
            out.append(_TIME_RE.sub(lambda m: first, s))
        out.append(_TIME_RE.sub(lambda m: str(int(m.group(1))) + ':' + m.group(2), s))
        out.append(_TIME_RE.sub(lambda m: m.group(1).zfill(2) + ':' + m.group(2), s))
        out.append(_TIME_RE.sub(lambda m: m.group(1) + m.group(2), s))
        out.append(_TIME_RE.sub(lambda m: m.group(1) + '.' + m.group(2), s))
        for fixed in ('00:00', '23:59', '24:00', '25:00', '12:60', '99:99'):
            out.append(_TIME_RE.sub(lambda m, f=fixed: f, s, count=1))
    nn = len(_NUM_RE.findall(s))
    if nn:
        for d in (1, -1, 2, -2, 10, -10, 100, -100, 5, -5):
            out.append(_shift_nums(s, d))
            if nn > 1:
                for w in range(min(nn, 6)):
                    out.append(_shift_nums(s, d, w))
        out.append(_NUM_RE.sub(lambda m: '0' * len(m.group(0)), s))
        out.append(_NUM_RE.sub(lambda m: '9' * len(m.group(0)), s))
        out.append(_NUM_RE.sub(lambda m: str(int(m.group(0))), s))
        out.append(_NUM_RE.sub(lambda m: m.group(0).zfill(len(m.group(0)) + 1), s))
        out.append(_NUM_RE.sub('', s))
        out.append(_NUM_RE.sub(lambda m: '-' + m.group(0), s, count=1))
        if re.fullmatch(r'\s*-?[0-9]+\s*', s):
            try:
                iv = int(s)
                out += [iv, iv + 1, float(iv)]
            except Exception:
                pass
    out += ['', ' ', s + ' ', ' ' + s, s.strip(), s.upper(), s.lower(),
            s.swapcase(), s.title(), s.capitalize(), s[::-1], s[:-1], s[1:],
            s + s, s + 'x', 'x' + s, s.replace(' ', ''), s + '\n', s + '0',
            '0' + s, s * 3, s[:len(s) // 2], 'x', '?', 'None', 'null', '0',
            '-', None, 0, len(s), [s], (s,), True, s + '!', s + s[-1:],
            s + '。']
    for a in ('-', '~', '–', '至', ',', '、', '/', ' ', ':', '_', '.', '|'):
        if a in s:
            out.append(a.join(s.split(a)[::-1]))
            for b in ('-', '~', ' ', '', ',', '/', '_'):
                if b != a:
                    out.append(s.replace(a, b))
    for i in range(min(len(s), 12)):
        out.append(s[:i] + s[i + 1:])
        if i + 1 < len(s):
            out.append(s[:i] + s[i + 1] + s[i] + s[i + 2:])
        ch = s[i]
        if ch in '0123456789':
            out.append(s[:i] + str((int(ch) + 1) % 10) + s[i + 1:])
        elif ch.isalpha():
            out.append(s[:i] + ('a' if ch != 'a' else 'b') + s[i + 1:])
        out.append(s[:i] + ch + ch + s[i + 1:])
    return out


def _scalar_alts(x):
    if x is None:
        return [0, '', False, [], (), -1, 1, 'None', [None], True, 'null']
    if isinstance(x, bool):
        return [not x, None, int(x), 1 - int(x), str(x), str(x).lower(), '',
                0.5, -1, 2, [x], 'yes' if x else 'no']
    if _isnum(x):
        return _num_alts(x)
    if isinstance(x, str):
        return _str_alts(x)
    return [None]


def _global(v):
    L = list(v)
    n = len(L)

    def mk(items):
        return _rebuild(v, items)

    yield tuple(L) if isinstance(v, list) else list(L)
    yield mk([])
    yield None
    if n:
        yield mk(L[:-1])
        yield mk(L[1:])
        yield mk(L + [L[-1]])
        yield mk([L[0]] + L)
        yield mk(L[::-1])
    yield mk(L + [0])
    yield mk([0] + L)
    yield mk(L + [None])
    if n == 0:
        for e in (1, -1, '', None, (), []):
            yield mk([e])
    for d in _MAP_DELTAS:
        yield _map(v, lambda x, d=d: x + d, lambda s, d=d: _shift_str(s, d))
    yield _map(v, lambda x: 0 * x, _ident)
    yield _map(v, lambda x: -x, _ident)
    yield _map(v, lambda x: x * 2, _ident)
    yield _map(v, lambda x: x // 2 if isinstance(x, int) else x / 2, _ident)
    yield _map(v, lambda x: x + 0.5, _ident)
    yield _map(v, _ident, lambda s: s.upper())
    yield _map(v, _ident, lambda s: s + ' ')
    yield _map(v, _ident, lambda s: '')
    if n:
        for rv in (False, True):
            try:
                yield mk(sorted(L, reverse=rv))
            except Exception:
                pass
        yield mk(L[1:] + L[:1])
        yield mk(L[-1:] + L[:-1])
        yield mk([L[0]] * n)
        yield mk([L[-1]] * n)
        yield mk(L + L)
        yield mk([v])
        if n == 1:
            yield L[0]
        uniq, ks = [], set()
        for e in L:
            k = repr(e)
            if k not in ks:
                ks.add(k)
                uniq.append(e)
        yield mk(uniq)
        if all(_isnum(e) for e in L):
            s = sum(L)
            yield mk([s] + [0 * e for e in L[1:]])
            yield mk([0 * e for e in L[:-1]] + [s])
            if all(isinstance(e, int) for e in L):
                q, r = divmod(s, n)
                yield mk([q + (1 if i < r else 0) for i in range(n)])
                yield mk([q + (1 if i >= n - r else 0) for i in range(n)])
                yield mk([q] * n)
            yield mk(L + [0])
        flat = []
        for e in L:
            if _isseq(e):
                flat.extend(e)
            else:
                flat.append(e)
        yield mk(flat)
        yield mk([tuple(e) if isinstance(e, list) else (list(e) if isinstance(e, tuple) else e) for e in L])
        yield mk([e[::-1] if (_isseq(e) or isinstance(e, str)) else e for e in L])
        try:
            yield mk(sorted(L, key=lambda e: e[-1] if (_isseq(e) and e) else e))
        except Exception:
            pass
        try:
            yield mk(sorted(L, key=lambda e: e[-1] if (_isseq(e) and e) else e, reverse=True))
        except Exception:
            pass


def _structural(v, seqs):
    for p in seqs:
        node = _get(v, p)
        L = list(node)
        n = len(L)

        def put(items, p=p, node=node):
            return _set(v, p, _rebuild(node, items))

        if p:
            yield put([])
            yield put(L[::-1])
            yield put(L + [L[-1]] if n else [0])
            yield put(L[:-1])
            yield _set(v, p, None)
            yield _set(v, p, tuple(L) if isinstance(node, list) else list(L))
        for i in range(n):
            yield put(L[:i] + L[i + 1:])
        for i in range(n):
            yield put(L[:i + 1] + L[i:])
        for i in range(n - 1):
            yield put(L[:i] + [L[i + 1], L[i]] + L[i + 2:])
        if n > 1:
            for i in range(n):
                j = i + 1 if i + 1 < n else i - 1
                yield put(L[:i] + [L[j]] + L[i + 1:])
        for i in range(n):
            e = L[i]
            if _isnum(e) and isinstance(e, int):
                yield put(L[:i] + [e - 1, 1] + L[i + 1:])
                yield put(L[:i] + [e, 0] + L[i + 1:])
        for i in range(n - 1):
            if _isnum(L[i]) and _isnum(L[i + 1]):
                yield put(L[:i] + [L[i] + L[i + 1]] + L[i + 2:])
        for i in range(n):
            yield put(L[:i] + [None] + L[i + 1:])
        for i in range(n):
            yield put(L[:i] + L[i + 1:] + [L[i]])
        for i in range(n):
            e = L[i]
            if _isseq(e):
                yield put(L[:i] + [tuple(e) if isinstance(e, list) else list(e)] + L[i + 1:])


def _leaf_single(v, nums, strs, others):
    entries = []
    for p in nums:
        entries.append((p, _num_alts(_get(v, p))))
    for p in strs:
        entries.append((p, _str_alts(_get(v, p))))
    for p in others:
        entries.append((p, _scalar_alts(_get(v, p))))
    entries.sort(key=lambda e: e[0])
    mx = max((len(a) for _, a in entries), default=0)
    for r in range(mx):
        for p, alts in entries:
            if r < len(alts):
                yield _set(v, p, alts[r])


def _pairwise(v, nums):
    m = len(nums)
    if m < 2:
        return
    vals = [_get(v, p) for p in nums]
    pairs = []
    for i in range(m - 1):
        pairs.append((i, i + 1))
        pairs.append((i + 1, i))
    for i in range(m):
        for j in range(m):
            if i != j and abs(i - j) > 1:
                pairs.append((i, j))

    def two(i, a, j, b):
        return _set(_set(v, nums[i], a), nums[j], b)

    kinds = [
        lambda i, j: two(i, vals[i] + 1, j, vals[j] - 1),
        lambda i, j: two(i, vals[j], j, vals[i]),
        lambda i, j: two(i, vals[i] + vals[j], j, 0 * vals[j]),
        lambda i, j: two(i, vals[i] + vals[j] + 1, j, -1),
        lambda i, j: two(i, vals[i] + 0.5, j, vals[j] - 0.5),
        lambda i, j: two(i, vals[i] + 10, j, vals[j] - 10),
        lambda i, j: two(i, vals[i] + 2, j, vals[j] - 2),
        lambda i, j: two(i, vals[i] + 5, j, vals[j] - 5),
    ]
    for chunk in (pairs[:12], pairs[12:]):
        for k in kinds:
            for i, j in chunk:
                yield k(i, j)


def _subtree_shift(v):
    L = list(v)
    idx = [i for i, e in enumerate(L) if _isseq(e) or isinstance(e, str)]
    if not idx:
        return
    for d in _TIME_DELTAS + (2, -2, 100, -100):
        def sh(e, d=d):
            return _map(e, lambda x, d=d: x + d, lambda s, d=d: _shift_str(s, d))
        for i in idx:
            yield _set(v, (i,), sh(L[i]))
        for i in idx:
            yield _rebuild(v, L[:i] + [sh(e) if k in idx else e
                                         for k, e in enumerate(L) if k >= i])


def _finish(value, groups):
    out = []
    seen = set()
    try:
        seen.add(repr(value))
    except Exception:
        pass
    gens = [iter(g) for g in groups]
    while gens and len(out) < _LIMIT:
        alive = []
        for g in gens:
            if len(out) >= _LIMIT:
                break
            done = False
            while True:
                try:
                    c = next(g)
                except StopIteration:
                    done = True
                    break
                except Exception:
                    done = True
                    break
                try:
                    k = repr(c)
                except Exception:
                    continue
                if k in seen:
                    continue
                seen.add(k)
                try:
                    eq = bool(c == value)
                except Exception:
                    eq = True
                if eq:
                    continue
                out.append(c)
                break
            if not done:
                alive.append(g)
        gens = alive
    return out[:_LIMIT]


def propose_alternatives(value) -> list:
    if not _isseq(value):
        try:
            cands = _scalar_alts(value)
        except Exception:
            cands = [None, 0, '']
        return _finish(value, [cands])
    nums, strs, others, seqs = [], [], [], []
    _walk(value, (), nums, strs, others, seqs)
    groups = [
        _global(value),
        _structural(value, seqs),
        _leaf_single(value, nums, strs, others),
        _pairwise(value, nums),
        _subtree_shift(value),
    ]
    return _finish(value, groups)
```

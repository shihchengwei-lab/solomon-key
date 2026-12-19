```python
import math
import re

_LIMIT = 500
_STOP = object()
_CN_DIG = '零一二三四五六七八九'
_CJK_SWAP = {
    '號': '号', '号': '號', '籤': '签', '签': '籤', '時': '时', '时': '時',
    '會': '会', '会': '會', '點': '点', '点': '點', '第': '', '名': '人',
    '分': '份', '份': '分', '上': '下', '下': '上', '午': '', '一': '1',
    '二': '2', '十': '10', '至': '到', '到': '至',
}
_SEP_GROUPS = (
    (',', '，', '、', ';', '；', ' ', '|', ''),
    (':', '：', '.', 'h', ''),
    ('-', '－', '~', '～', '—', '至', '到', '_', '/', ' '),
)


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _is_seq(x):
    return isinstance(x, (list, tuple))


def _mkf(x):
    return tuple if isinstance(x, tuple) else list


def _idx(m, k):
    if m <= 0:
        return []
    if m <= 2 * k:
        return list(range(m))
    return list(range(k)) + list(range(m - k, m))


def _rr(lists):
    m = max((len(l) for l in lists), default=0)
    for r in range(m):
        for l in lists:
            if r < len(l):
                yield l[r]


def _fw(s):
    out = []
    for c in s:
        if '!' <= c <= '~':
            out.append(chr(ord(c) + 0xFEE0))
        elif c == ' ':
            out.append('\u3000')
        else:
            out.append(c)
    return ''.join(out)


def _hw(s):
    out = []
    for c in s:
        if '\uff01' <= c <= '\uff5e':
            out.append(chr(ord(c) - 0xFEE0))
        elif c == '\u3000':
            out.append(' ')
        else:
            out.append(c)
    return ''.join(out)


def _cn(n):
    if n < 0 or n >= 10000:
        return None
    if n < 10:
        return _CN_DIG[n]
    res = ''
    zero = False
    for u, ch in ((1000, '千'), (100, '百'), (10, '十')):
        d, n = divmod(n, u)
        if d:
            if zero:
                res += '零'
                zero = False
            res += _CN_DIG[d] + ch
        elif res:
            zero = True
    if n:
        if zero:
            res += '零'
        res += _CN_DIG[n]
    if res.startswith('一十'):
        res = res[1:]
    return res


def _interleave(gens, base, limit):
    out = []
    seen = set()
    try:
        seen.add(repr(base))
    except Exception:
        pass
    active = list(gens)
    while active and len(out) < limit:
        nxt = []
        for g in active:
            if len(out) >= limit:
                break
            while True:
                try:
                    c = next(g)
                except StopIteration:
                    c = _STOP
                except Exception:
                    c = _STOP
                if c is _STOP:
                    break
                try:
                    if c == base:
                        continue
                    k = repr(c)
                except Exception:
                    continue
                if k in seen:
                    continue
                seen.add(k)
                out.append(c)
                nxt.append(g)
                break
        active = nxt
    return out


# ---------- scalars ----------

def _int_muts(n):
    fs = (
        lambda: n + 1, lambda: n - 1, lambda: 0, lambda: -n, lambda: n * 2,
        lambda: n // 2, lambda: n + 10, lambda: n - 10, lambda: 1, lambda: -1,
        lambda: n + 2, lambda: n - 2, lambda: n * 10, lambda: n // 10,
        lambda: n + 100, lambda: n - 100, lambda: n + 5, lambda: n - 5,
        lambda: n * 3, lambda: n + 3, lambda: n - 3, lambda: n - n % 10,
        lambda: n - n % 10 + 10, lambda: n - n % 100, lambda: n - n % 100 + 100,
        lambda: n * 100, lambda: n + 1000, lambda: n - 1000, lambda: 10 ** 6,
        lambda: -(10 ** 6), lambda: 2 ** 31, lambda: 2 ** 63, lambda: n + 0.5,
        lambda: n - 0.5, lambda: n + 0.01, lambda: str(n), lambda: None,
        lambda: True, lambda: False, lambda: [n], lambda: '',
        lambda: str(n).zfill(len(str(n)) + 1), lambda: abs(n) + 1,
        lambda: -abs(n) - 1,
    )
    for f in fs:
        try:
            yield f()
        except Exception:
            pass


def _float_muts(x):
    fs = (
        lambda: x + 1, lambda: x - 1, lambda: x + 0.5, lambda: x - 0.5,
        lambda: x + 0.01, lambda: x - 0.01, lambda: round(x), lambda: math.floor(x),
        lambda: math.ceil(x), lambda: round(x, 1), lambda: round(x, 2),
        lambda: x * 2, lambda: x / 2, lambda: -x, lambda: 0.0, lambda: x * 10,
        lambda: x / 10, lambda: x + 100, lambda: x + 0.001, lambda: str(x),
        lambda: None, lambda: int(x) + 1, lambda: float('inf'), lambda: [x],
    )
    for f in fs:
        try:
            yield f()
        except Exception:
            pass


def _bool_muts(b):
    for c in (not b, None, str(b), str(b).lower(), int(not b), 2, -1, '', [b],
              'yes' if b else 'no', 0, 1):
        yield c


def _none_muts():
    for c in (0, '', [], False, 'None', (), -1, 1, 'null', [None], True, {}):
        yield c


def _generic(v):
    yield None
    yield ''
    yield 0
    yield []
    try:
        yield str(v)
    except Exception:
        pass
    yield [v]
    yield (v,)
    yield -1
    yield True
    yield False
    yield ()


# ---------- strings ----------

def _str_digit(s):
    toks = re.findall(r'\d+|\D+', s)
    if not toks:
        return
    lists = []

    def rep(i, t):
        return ''.join(toks[:i]) + t + ''.join(toks[i + 1:])

    for i, t in enumerate(toks[:24]):
        if re.fullmatch(r'\d+', t):
            try:
                k = int(t)
            except Exception:
                continue
            w = len(t)
            cands = [
                str(k + 1).zfill(w),
                str(k - 1).zfill(w) if k > 0 else str(k + 2).zfill(w),
                str(k), str(k).zfill(w + 1), str(k).zfill(max(w - 1, 1)),
                str(k + 10).zfill(w), _fw(str(k).zfill(w)), _cn(k),
                str(k * 10).zfill(w), str(k + 100).zfill(w), str(k // 10).zfill(w),
                '0' * w, '9' * w, '', t + t, str(k + 1), ' ' + t, t + ' ',
            ]
        else:
            cands = [
                '', t + t, t.strip(), t + ' ', ' ' + t, t.replace(' ', ''),
                t[:-1], t[1:], _fw(t), _hw(t),
                ''.join(_CJK_SWAP.get(c, c) for c in t),
            ]
        lists.append([rep(i, c) for c in cands if c is not None])
    for c in _rr(lists):
        yield c


def _str_whole(s):
    c = [
        '', s + ' ', ' ' + s, s.strip(), s.upper(), s.lower(), s.swapcase(),
        s.title(), s[:-1], s[1:], s[::-1], s + s, s.replace(' ', ''), _fw(s),
        _hw(s), ''.join(_CJK_SWAP.get(ch, ch) for ch in s),
        s + (s[-1:] or 'a'), (s[:1] or 'a') + s, s + '0', '0' + s,
        s.zfill(len(s) + 1), s + 'x', 'x', '0', s + '\n', s.replace(' ', '  '),
        s.center(len(s) + 2), None, [s], list(s), s.split(), str(len(s)),
    ]
    if re.fullmatch(r'\s*-?\d+\s*', s):
        try:
            k = int(s)
            c.append(k)
            c.append(k + 1)
        except Exception:
            pass
    else:
        try:
            c.append(float(s))
        except Exception:
            pass
    for x in c:
        yield x


def _str_sep(s):
    cnt = 0
    for g in _SEP_GROUPS:
        for c in g:
            if c and c in s:
                for d in g:
                    if d != c:
                        yield s.replace(c, d)
                        yield s.replace(c, d, 1)
                        cnt += 2
                        if cnt >= 60:
                            return


def _str_char(s):
    n = len(s)
    lists = []
    for i in _idx(n, 6):
        r = [s[:i] + s[i + 1:], s[:i] + s[i] + s[i:]]
        if i + 1 < n:
            r.append(s[:i] + s[i + 1] + s[i] + s[i + 2:])
        try:
            r.append(s[:i] + chr(ord(s[i]) + 1) + s[i + 1:])
        except Exception:
            pass
        if s[i] in _CJK_SWAP:
            r.append(s[:i] + _CJK_SWAP[s[i]] + s[i + 1:])
        lists.append(r)
    for c in _rr(lists):
        yield c


# ---------- sequences ----------

def _swap_inner(x):
    if isinstance(x, tuple):
        return list(x)
    if isinstance(x, list):
        return tuple(x)
    return x


def _map_leaves(x, f):
    if _is_seq(x):
        return _mkf(x)(_map_leaves(y, f) for y in x)
    return f(x)


_LEAF_FNS = (
    lambda x: x + 1 if _is_num(x) else x,
    lambda x: x - 1 if _is_num(x) else x,
    lambda x: x.upper() if isinstance(x, str) else x,
    lambda x: x + ' ' if isinstance(x, str) else x,
    lambda x: x * 2 if _is_num(x) else x,
    lambda x: str(x) if _is_num(x) else x,
    lambda x: x.lower() if isinstance(x, str) else x,
    lambda x: x.strip() if isinstance(x, str) else x,
    lambda x: _fw(x) if isinstance(x, str) else x,
    lambda x: (not x) if isinstance(x, bool) else x,
    lambda x: -x if _is_num(x) else x,
    lambda x: x + 10 if _is_num(x) else x,
    lambda x: x[::-1] if isinstance(x, str) else x,
    lambda x: int(x) if isinstance(x, str) and re.fullmatch(r'-?\d+', x) else x,
)


def _seq_elem(L, mk, n):
    sel = _idx(n, 20)
    if not sel:
        return
    cl = max(6, min(40, 320 // len(sel)))
    cvs = [_variants(L[i], cl) for i in sel]
    for r in range(cl):
        for i, cv in zip(sel, cvs):
            if r < len(cv):
                M = L[:]
                M[i] = cv[r]
                yield mk(M)


def _seq_order(L, mk, n):
    if n < 2:
        return
    yield mk(L[::-1])
    try:
        yield mk(sorted(L))
    except Exception:
        pass
    try:
        yield mk(sorted(L, reverse=True))
    except Exception:
        pass
    yield mk([L[-1]] + L[1:-1] + [L[0]])
    yield mk(L[1:] + L[:1])
    yield mk(L[-1:] + L[:-1])
    for i in _idx(n - 1, 8):
        M = L[:]
        M[i], M[i + 1] = M[i + 1], M[i]
        yield mk(M)
    for i in _idx(n - 2, 3):
        M = L[:]
        M[i], M[i + 2] = M[i + 2], M[i]
        yield mk(M)
    try:
        yield mk(sorted(L, key=repr))
    except Exception:
        pass
    try:
        yield mk(sorted(L, key=lambda x: len(x) if isinstance(x, (str, list, tuple)) else 0))
    except Exception:
        pass


def _seq_num(L, mk, n):
    num = [i for i in range(n) if _is_num(L[i])]
    if len(num) > 24:
        num = num[:12] + num[-12:]
    m = len(num)
    if m == 0:
        return

    def tr(i, j, amt):
        M = L[:]
        M[i] = M[i] - amt
        M[j] = M[j] + amt
        return mk(M)

    for a in range(m - 1):
        i, j = num[a], num[a + 1]
        yield tr(i, j, 1)
        yield tr(j, i, 1)
    if m >= 2:
        yield tr(num[0], num[-1], 1)
        yield tr(num[-1], num[0], 1)
        yield tr(num[0], num[1], 0.5)
    for a in range(m):
        i = num[a]
        j = num[a + 1] if a + 1 < m else num[0]
        x = L[i]
        if j == i:
            M = L[:]
            M[i] = -1
            yield mk(M)
            continue
        yield tr(i, j, x + 1)
        yield tr(i, j, x)
        h = x // 2 if isinstance(x, int) else x / 2
        yield tr(i, j, h)
    for d in range(2, min(m, 6)):
        for a in range(m - d):
            i, j = num[a], num[a + d]
            yield tr(i, j, 1)
            yield tr(j, i, 1)


def _seq_len(L, mk, n):
    if n:
        yield mk(L[:-1])
        yield mk(L[1:])
    yield mk([])
    if n:
        yield mk(L + [L[-1]])
        yield mk([L[0]] + L)
    if any(_is_num(x) for x in L):
        yield mk(L + [0])
        yield mk([0] + L)
    for i in _idx(n, 5):
        x = L[i]
        if _is_num(x):
            yield mk(L[:i] + [x - 1, 1] + L[i + 1:])
            h = x // 2 if isinstance(x, int) else x / 2
            yield mk(L[:i] + [h, x - h] + L[i + 1:])
            yield mk(L[:i] + [x, 0] + L[i + 1:])
        elif isinstance(x, str) and len(x) >= 2:
            h = len(x) // 2
            yield mk(L[:i] + [x[:h], x[h:]] + L[i + 1:])
    for i in _idx(n - 1, 5):
        a, b = L[i], L[i + 1]
        if (_is_num(a) and _is_num(b)) or (isinstance(a, str) and isinstance(b, str)):
            yield mk(L[:i] + [a + b] + L[i + 2:])
    for i in _idx(n, 8):
        yield mk(L[:i] + L[i + 1:])
    for i in _idx(n, 5):
        yield mk(L[:i + 1] + [L[i]] + L[i + 1:])
    yield mk(L + [None])
    if any(isinstance(x, str) for x in L):
        yield mk(L + [''])
    if any(_is_seq(x) for x in L):
        yield mk(L + [[]])
    yield mk(L + L)
    if n >= 2:
        yield mk(L[: n // 2])
        yield mk(L[n // 2:])
    if n:
        yield mk(L + [L[0]])


def _seq_chunk(L, mk, n):
    if n == 0 or not all(_is_seq(x) for x in L):
        return
    types = [_mkf(x) for x in L]

    def build(cs):
        return mk([types[min(k, n - 1)](c) for k, c in enumerate(cs)])

    ch = [list(x) for x in L]
    for i in _idx(n - 1, 8):
        a, b = ch[i], ch[i + 1]
        if a:
            cs = [c[:] for c in ch]
            cs[i] = a[:-1]
            cs[i + 1] = [a[-1]] + b
            yield build(cs)
        if b:
            cs = [c[:] for c in ch]
            cs[i] = a + [b[0]]
            cs[i + 1] = b[1:]
            yield build(cs)
    yield build(ch + [[]])
    yield build([[]] + ch)
    for i in _idx(n - 1, 5):
        yield build(ch[:i] + [ch[i] + ch[i + 1]] + ch[i + 2:])
    for i in _idx(n, 5):
        c = ch[i]
        if len(c) >= 2:
            h = len(c) // 2
            yield build(ch[:i] + [c[:h], c[h:]] + ch[i + 1:])
    flat = [x for c in ch for x in c]
    t = len(flat)
    if t:
        yield build([flat])
        if t <= 300:
            yield build([[x] for x in flat])
        for k in range(1, min(t, 12) + 1):
            yield build([flat[p:p + k] for p in range(0, t, k)])
            r = t % k
            if r:
                yield build([flat[:r]] + [flat[p:p + k] for p in range(r, t, k)])
        if n >= 2:
            base, extra = divmod(t, n)
            for front in (True, False):
                sizes = []
                for k in range(n):
                    if front:
                        sizes.append(base + (1 if k < extra else 0))
                    else:
                        sizes.append(base + (1 if k >= n - extra else 0))
                cs = []
                p = 0
                for sz in sizes:
                    cs.append(flat[p:p + sz])
                    p += sz
                yield build(cs)
    yield build([c[::-1] for c in ch])
    try:
        yield build([sorted(c) for c in ch])
    except Exception:
        pass
    for i in _idx(n, 4):
        cs = [c[:] for c in ch]
        cs[i] = cs[i][::-1]
        yield build(cs)


def _seq_global(v, L, mk, n):
    yield (list(L) if isinstance(v, tuple) else tuple(L))
    if any(_is_seq(x) for x in L):
        yield mk([_swap_inner(x) for x in L])
        flat = []
        for x in L:
            if _is_seq(x):
                flat.extend(x)
            else:
                flat.append(x)
        yield mk(flat)
    yield [v]
    for f in _LEAF_FNS:
        try:
            yield _map_leaves(v, f)
        except Exception:
            pass
    if n <= 500:
        uniq = []
        for x in L:
            if x not in uniq:
                uniq.append(x)
        yield mk(uniq)
    if n:
        yield mk([L[0]] * n)
        yield mk([L[-1]] * n)


def _seq_cats(v):
    L = list(v)
    n = len(L)
    T = _mkf(v)

    def mk(xs):
        return T(xs)

    e = _seq_elem(L, mk, n)
    return [e, _seq_order(L, mk, n), e, _seq_num(L, mk, n), _seq_len(L, mk, n),
            _seq_chunk(L, mk, n), _seq_global(v, L, mk, n)]


def _dict_muts(d):
    yield {}
    keys = list(d)[:20]
    for k in keys:
        M = dict(d)
        del M[k]
        yield M
    for k in keys:
        for c in _variants(d[k], 6):
            M = dict(d)
            M[k] = c
            yield M


def _variants(v, limit):
    if _is_seq(v):
        cats = _seq_cats(v) + [_generic(v)]
    elif isinstance(v, str):
        d = _str_digit(v)
        cats = [d, _str_whole(v), d, _str_sep(v), _str_char(v), _generic(v)]
    elif isinstance(v, bool):
        m = _bool_muts(v)
        cats = [m, m, _generic(v)]
    elif isinstance(v, int):
        m = _int_muts(v)
        cats = [m, m, _generic(v)]
    elif isinstance(v, float):
        m = _float_muts(v)
        cats = [m, m, _generic(v)]
    elif v is None:
        m = _none_muts()
        cats = [m, m, _generic(v)]
    elif isinstance(v, dict):
        m = _dict_muts(v)
        cats = [m, m, _generic(v)]
    else:
        cats = [_generic(v)]
    return _interleave(cats, v, limit)


def propose_alternatives(value) -> list:
    try:
        out = _variants(value, _LIMIT)
    except Exception:
        out = []
    if not out:
        try:
            out = _interleave([_generic(value)], value, _LIMIT)
        except Exception:
            out = []
    return list(out[:_LIMIT])
```

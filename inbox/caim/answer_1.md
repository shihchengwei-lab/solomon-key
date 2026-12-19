```python
import itertools
import re

_LIMIT = 500
_TIME_RE = re.compile(r'(\d{1,2})([:：])(\d{2})')
_DIGIT_RE = re.compile(r'\d+')


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _same(a, b):
    try:
        return bool(a == b)
    except Exception:
        return True


class _Bag:
    def __init__(self, ref, limit):
        self.ref = ref
        self.limit = limit
        self.items = []
        self.seen = set()

    def full(self):
        return len(self.items) >= self.limit

    def add(self, x):
        if self.full():
            return
        try:
            k = type(x).__name__ + ':' + repr(x)
        except Exception:
            return
        if k in self.seen:
            return
        self.seen.add(k)
        if _same(x, self.ref):
            return
        self.items.append(x)


def _round_robin(bag, gens):
    its = [iter(g) for g in gens if g is not None]
    while its and not bag.full():
        nxt = []
        for it in its:
            if bag.full():
                break
            try:
                x = next(it)
            except StopIteration:
                continue
            except Exception:
                continue
            bag.add(x)
            nxt.append(it)
        its = nxt


# ---------------------------------------------------------------- deep maps

def _deep(x, fn=None, fs=None):
    if _is_num(x):
        return fn(x) if fn is not None else x
    if isinstance(x, str):
        return fs(x) if fs is not None else x
    if isinstance(x, list):
        return [_deep(e, fn, fs) for e in x]
    if isinstance(x, tuple):
        return tuple(_deep(e, fn, fs) for e in x)
    if isinstance(x, dict):
        return {k: _deep(v, fn, fs) for k, v in x.items()}
    return x


def _deep_seq_swap(x, top=True):
    if isinstance(x, list):
        inner = [_deep_seq_swap(e, False) for e in x]
        return inner if top else tuple(inner)
    if isinstance(x, tuple):
        inner = [_deep_seq_swap(e, False) for e in x]
        return tuple(inner) if top else inner
    return x


def _time_shift(s, mins, only=None):
    cnt = [-1]

    def rep(m):
        cnt[0] += 1
        if only is not None and cnt[0] != only:
            return m.group(0)
        h = int(m.group(1))
        mi = int(m.group(3))
        t = (h * 60 + mi + mins) % 1440
        hh, mm = t // 60, t % 60
        hs = '%02d' % hh if len(m.group(1)) == 2 else str(hh)
        return hs + m.group(2) + '%02d' % mm

    return _TIME_RE.sub(rep, s)


def _num_shift_all(s, d):
    def rep(m):
        g = m.group()
        n = int(g) + d
        if n < 0:
            return '-' + str(-n)
        return str(n).zfill(len(g))
    return _DIGIT_RE.sub(rep, s)


# ---------------------------------------------------------------- scalars

def _int_c(v):
    for c in (v + 1, v - 1, 0, -v, v + 2, v - 2, v * 2, v // 2, -1, 1,
              v + 10, v - 10, v + 0.5, v - 0.5, str(v), None,
              v * 10, v + 100, v - 100, 10 ** 9, -(10 ** 9),
              v + 3, v - 3, v + 5, v - 5, v + 7):
        yield c
    for m in (5, 10, 100, 1000):
        lo = (v // m) * m
        yield lo
        yield lo + m
    for c in (v * 3, v // 3, v * 100, v // 10, v // 100, abs(v) + 1,
              2 ** 31, 2 ** 63, v + 1000, float(v) + 0.1, True, False,
              [v], (v,), float('inf'), -float('inf'), float('nan')):
        yield c


def _float_c(v):
    import math
    for c in (v + 1, v - 1, v + 0.1, v - 0.1, v + 0.01, v - 0.01, 0.0, -v,
              v * 2, v / 2, round(v), round(v, 1), round(v, 2),
              math.floor(v), math.ceil(v), int(v) + 0.5, v + 0.5, v - 0.5,
              str(v), None, v * 10, v + 100, 1e9, -1e9, -1.0, 1.0,
              float('inf'), -float('inf'), float('nan'), [v], (v,)):
        yield c


def _bool_c(v):
    for c in (not v, None, 1, 0, 2, -1, str(v), str(v).lower(),
              'yes', 'no', '', [v], (v,)):
        yield c


def _none_c():
    for c in (0, '', [], (), False, 'None', 'null', 'none', -1, 0.0,
              [None], (None,), 'nil'):
        yield c


def _misc_c(x):
    for c in (None, 0, '', [], (), str(x), [x]):
        yield c


# ---------------------------------------------------------------- strings

def _str_time(s):
    ms = list(_TIME_RE.finditer(s))
    if not ms:
        return
    for d in (30, -30, 60, -60, 15, -15, 1, -1, 120, -120, 5, -5, 10, -10):
        yield _time_shift(s, d)
        if len(ms) > 1:
            for k in range(len(ms)):
                yield _time_shift(s, d, k)
    if len(ms) >= 2:
        a, b = ms[0], ms[-1]
        yield (s[:a.start()] + b.group(0) + s[a.end():b.start()]
               + a.group(0) + s[b.end():])
        yield s[:b.start()] + a.group(0) + s[b.end():]
        yield s[:a.start()] + b.group(0) + s[a.end():]
    for m in ms:
        pre, post = s[:m.start()], s[m.end():]
        h, sep, mi = m.group(1), m.group(2), m.group(3)
        for rep in ('24:00', '23:59', '00:00', '25:00', '12:60', '12:00',
                    '06:00', '18:00', '00:01'):
            yield pre + rep.replace(':', sep) + post
        yield pre + str(int(h)) + sep + mi + post
        yield pre + h.zfill(2) + sep + mi + post
        yield pre + '0' + h + sep + mi + post
        yield pre + h + sep + mi + ':00' + post
        for alt in (':', '：', '.', '-', ''):
            if alt != sep:
                yield pre + h + alt + mi + post


def _str_digits(s):
    ms = list(_DIGIT_RE.finditer(s))
    if not ms:
        return
    for d in (1, -1, 2, -2, 10, -10, 5, -5, 100, 30, -30, 60):
        for m in ms:
            g = m.group()
            n = int(g) + d
            rep = ('-' + str(-n)) if n < 0 else str(n).zfill(len(g))
            yield s[:m.start()] + rep + s[m.end():]
        if len(ms) > 1:
            yield _num_shift_all(s, d)
    for m in ms:
        g = m.group()
        for rep in (str(int(g)), g.zfill(len(g) + 1), '0', '99', '60',
                    '24', '0' * len(g), '9' * len(g), '-' + g, g + '.5'):
            yield s[:m.start()] + rep + s[m.end():]
    try:
        yield int(s)
    except Exception:
        pass


def _str_chars(s):
    for c in ('', s.strip(), ' ' + s, s + ' ', s.upper(), s.lower(),
              s.swapcase(), s.title(), s[:-1], s[1:], s + s[-1:], s[::-1],
              s + s, s.replace(' ', ''), s + '\n', '\t' + s):
        yield c
    n = len(s)
    for i in range(min(n, 24)):
        c = s[i]
        yield s[:i] + s[i + 1:]
        if not c.isdigit():
            for d in (1, -1):
                o = ord(c) + d
                if 0 <= o < 0x110000 and not (0xD800 <= o <= 0xDFFF):
                    yield s[:i] + chr(o) + s[i + 1:]
        if i + 1 < n:
            yield s[:i] + s[i + 1] + c + s[i + 2:]
        yield s[:i] + c + s[i:]
    fw = ''.join(chr(ord(c) + 0xFEE0) if '!' <= c <= '~' else c for c in s)
    yield fw
    hw = ''.join(chr(ord(c) - 0xFEE0) if '！' <= c <= '～' else c for c in s)
    yield hw
    for a, b in ((':', '：'), ('：', ':'), ('-', '~'), ('~', '-'),
                 ('-', '–'), (',', '，'), ('，', ','), (' ', '　'),
                 ('/', '-'), ('、', ','), ('.', ',')):
        if a in s:
            yield s.replace(a, b)


def _str_tokens(s):
    for sep in (',', '，', '、', '-', '~', ' ', '/', '|', ';'):
        if sep in s:
            parts = s.split(sep)
            if len(parts) > 1:
                yield sep.join(reversed(parts))
                yield sep.join(parts[:-1])
                yield sep.join(parts[1:])
                yield sep.join(parts + parts[-1:])
                yield sep.join(parts[:1] + parts)


def _str_types(s):
    for c in (None, 0, [s], (s,), s.encode('utf-8', 'ignore').decode()
              + '\u200b', False, [], s.split()):
        yield c


# ---------------------------------------------------------------- sequences

def _seq_tweak(L, mk, depth):
    n = len(L)
    if n == 0 or depth > 4:
        return
    per = 40 if depth == 0 else (16 if depth == 1 else 8)
    per = max(6, min(per, 600 // n))
    alts = [_props(e, depth + 1, per) for e in L]
    for r in range(per):
        for i in range(n):
            if r < len(alts[i]):
                M = L[:]
                M[i] = alts[i][r]
                yield mk(M)


def _seq_order(L, mk):
    n = len(L)
    if n < 2:
        return
    yield mk(L[::-1])
    try:
        s = sorted(L)
    except Exception:
        s = None
    if s is not None:
        yield mk(s)
        yield mk(s[::-1])
    for i in range(n - 1):
        M = L[:]
        M[i], M[i + 1] = M[i + 1], M[i]
        yield mk(M)
    M = L[:]
    M[0], M[-1] = M[-1], M[0]
    yield mk(M)
    for k in range(1, n):
        yield mk(L[k:] + L[:k])
    if n <= 6:
        for p in itertools.islice(itertools.permutations(L), 720):
            yield mk(list(p))
    else:
        cnt = 0
        for i in range(n):
            for j in range(i + 2, n):
                M = L[:]
                M[i], M[j] = M[j], M[i]
                yield mk(M)
                cnt += 1
                if cnt > 200:
                    return


def _seq_length(L, mk):
    n = len(L)
    yield mk([])
    for i in range(n):
        yield mk(L[:i] + L[i + 1:])
    if n:
        yield mk(L + [L[-1]])
        yield mk([L[0]] + L)
    for i in range(n):
        yield mk(L[:i + 1] + [L[i]] + L[i + 1:])
    if n > 1:
        yield mk(L[:1])
        yield mk(L[-1:])
        yield mk(L[:-1])
        yield mk(L[1:])
    yield mk(L + L)
    cnt = 0
    for i in range(n):
        for j in range(n):
            if i != j and not _same(L[i], L[j]):
                M = L[:]
                M[i] = L[j]
                yield mk(M)
                cnt += 1
                if cnt > 150:
                    return


def _even_split(total, k, front=True):
    if k <= 0:
        return []
    q, r = divmod(total, k)
    out = [q] * k
    for t in range(r):
        if front:
            out[t] += 1
        else:
            out[k - 1 - t] += 1
    return out


def _seq_transfer(L, mk):
    idx = [i for i, e in enumerate(L) if _is_num(e)]
    if len(idx) < 2:
        return
    for kind in ('1', 'all', 'neg', '2', 'half', '10', 'small'):
        for i in idx:
            for j in idx:
                if i == j:
                    continue
                a = L[i]
                if kind == '1':
                    amt = 1
                elif kind == 'all':
                    amt = a
                elif kind == 'neg':
                    amt = a + 1
                elif kind == '2':
                    amt = 2
                elif kind == 'half':
                    amt = a // 2 if isinstance(a, int) else a / 2
                elif kind == '10':
                    amt = 10
                else:
                    if not any(isinstance(L[t], float) for t in idx):
                        continue
                    amt = 0.01
                M = L[:]
                M[i] = M[i] - amt
                M[j] = M[j] + amt
                yield mk(M)
    if len(idx) == len(L) and all(isinstance(e, int) for e in L):
        total = sum(L)
        n = len(L)
        for k in (n - 1, n + 1, 1, 2 * n, n + 2):
            for front in (True, False):
                yield mk(_even_split(total, k, front))
        for front in (True, False):
            yield mk(_even_split(total, n, front))
            yield mk(_even_split(total + 1, n, front))
            yield mk(_even_split(total - 1, n, front))
        yield mk([total] + [0] * (n - 1))
        yield mk([0] * (n - 1) + [total])


def _seq_global(L, mk, x, depth):
    n = len(L)
    for d in (1, -1):
        yield _deep(x, lambda v, d=d: v + d)
    for m in (30, -30, 60, -60):
        yield _deep(x, None, lambda s, m=m: _time_shift(s, m))
    yield (tuple(L) if isinstance(x, list) else list(L))
    yield _deep_seq_swap(x)
    for f in (lambda v: v * 2, lambda v: 0, lambda v: -v,
              lambda v: v + 0.5, str, lambda v: v + 10, lambda v: v - 10,
              lambda v: v + 100, lambda v: v + 2, lambda v: v - 2,
              lambda v: v // 2 if isinstance(v, int) else v / 2):
        yield _deep(x, f)
    for fs in (lambda s: _num_shift_all(s, 1), lambda s: _num_shift_all(s, -1),
               lambda s: s + ' ', lambda s: s.upper(), lambda s: '',
               lambda s: s.lower()):
        yield _deep(x, None, fs)
    yield [x]
    flat = []
    for e in L:
        if isinstance(e, (list, tuple)):
            flat.extend(e)
        else:
            flat.append(e)
    yield mk(flat)
    if n:
        yield mk([L[0]] * n)
        yield mk([L[-1]] * n)
        yield mk([None] * n)
        for i in range(n):
            M = L[:]
            M[i] = None
            yield mk(M)
    if depth == 0:
        for c in (None, 0, '', False, str(x)):
            yield c


def _seq_rows(L, mk, depth):
    n = len(L)
    rows = n >= 2 and all(isinstance(e, (list, tuple)) for e in L)
    if rows and len(set(len(e) for e in L)) == 1 and len(L[0]) >= 1:
        m = len(L[0])
        for c in range(m):
            for i in range(n):
                for j in range(i + 1, n):
                    if not _same(L[i][c], L[j][c]):
                        Ri, Rj = list(L[i]), list(L[j])
                        Ri[c], Rj[c] = Rj[c], Ri[c]
                        M = L[:]
                        M[i] = type(L[i])(Ri)
                        M[j] = type(L[j])(Rj)
                        yield mk(M)
        if m >= 2:
            for i in range(n - 1):
                R = list(L[i])
                R[-1] = L[i + 1][-1]
                yield mk(L[:i] + [type(L[i])(R)] + L[i + 2:])
                M = L[:]
                M[i] = type(L[i])(R)
                yield mk(M)
                R2 = list(L[i])
                R2[-1] = L[i + 1][0]
                M = L[:]
                M[i] = type(L[i])(R2)
                yield mk(M)
                R3 = list(L[i + 1])
                R3[0] = L[i][0]
                M = L[:]
                M[i + 1] = type(L[i + 1])(R3)
                yield mk(M)
                R4 = list(L[i + 1])
                R4[0] = L[i][-1]
                M = L[:]
                M[i + 1] = type(L[i + 1])(R4)
                yield mk(M)
        for c in range(m):
            if all(_is_num(r[c]) for r in L):
                for amt_kind in ('1', 'all', '2'):
                    for i in range(n):
                        for j in range(n):
                            if i == j:
                                continue
                            amt = 1 if amt_kind == '1' else (
                                2 if amt_kind == '2' else L[i][c])
                            Ri, Rj = list(L[i]), list(L[j])
                            Ri[c] -= amt
                            Rj[c] += amt
                            M = L[:]
                            M[i] = type(L[i])(Ri)
                            M[j] = type(L[j])(Rj)
                            yield mk(M)
            for i in range(n):
                for j in range(n):
                    if i != j and not _same(L[i][c], L[j][c]):
                        Rj = list(L[j])
                        Rj[c] = L[i][c]
                        M = L[:]
                        M[j] = type(L[j])(Rj)
                        yield mk(M)
    if n and depth < 3:
        for a in _props(L[-1], depth + 1, 10):
            yield mk(L + [a])
        for a in _props(L[0], depth + 1, 6):
            yield mk([a] + L)


def _dict_gens(x, depth):
    keys = list(x.keys())

    def drops():
        yield {}
        for k in keys:
            yield {kk: vv for kk, vv in x.items() if kk != k}
        d = dict(x)
        d['_extra'] = None
        yield d

    def tweaks():
        if depth > 4:
            return
        alts = {k: _props(x[k], depth + 1, 12) for k in keys}
        for r in range(12):
            for k in keys:
                if r < len(alts[k]):
                    d = dict(x)
                    d[k] = alts[k][r]
                    yield d

    def misc():
        yield None
        yield list(x.items())
        yield list(x.values())

    return [tweaks(), drops(), misc()]


# ---------------------------------------------------------------- dispatcher

def _props(x, depth, limit):
    bag = _Bag(x, limit)
    if isinstance(x, bool):
        gens = [_bool_c(x)]
    elif isinstance(x, int):
        gens = [_int_c(x)]
    elif isinstance(x, float):
        gens = [_float_c(x)]
    elif isinstance(x, str):
        gens = [_str_time(x), _str_digits(x), _str_chars(x),
                _str_tokens(x), _str_types(x)]
    elif x is None:
        gens = [_none_c()]
    elif isinstance(x, (list, tuple)):
        L = list(x)
        mk = tuple if isinstance(x, tuple) else list
        gens = [_seq_tweak(L, mk, depth), _seq_order(L, mk),
                _seq_transfer(L, mk), _seq_length(L, mk),
                _seq_rows(L, mk, depth), _seq_global(L, mk, x, depth)]
    elif isinstance(x, dict):
        gens = _dict_gens(x, depth)
    else:
        gens = [_misc_c(x)]
    _round_robin(bag, gens)
    return bag.items


def propose_alternatives(value) -> list:
    try:
        out = _props(value, 0, _LIMIT)
    except Exception:
        out = []
    if not out:
        bag = _Bag(value, _LIMIT)
        for c in (None, 0, 1, -1, '', [], (), True, False, [value]):
            bag.add(c)
        out = bag.items
    return list(out[:_LIMIT])
```

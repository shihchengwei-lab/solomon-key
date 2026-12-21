import math
import re

_DELTAS = (1, -1, 10, -10, 5, -5, 30, -30, 60, -60, 2, -2, 15, -15, 100, -100, 12, -12, 3, -3)
_SETS = (0, 99, 24, 23, 25, 59, 60, 61, 12, 13, 1, 9, 10, 100, 999)
_CN = "零一二三四五六七八九"
_SEPS = ("、", ",", "，", " ", ";", "/")
_TRE = re.compile(r'(\d{1,2}):(\d{2})')
_CNRUN = re.compile(r'[零〇一二兩三四五六七八九十百]+')
_CNDIG = dict(zip("零〇一二兩三四五六七八九", (0, 0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9)))
_FULLW = str.maketrans("0123456789", "０１２３４５６７８９")
_FALLBACK = [None, 0, 1, -1, "", " ", [], (), True, False, "x", [None], 0.5, 1000000000]


# ---------- small helpers ----------

def _safe(f, *args):
    try:
        return f(*args)
    except Exception:
        return []


def _rr(groups, cap):
    """Round-robin: item 0 of every group, then item 1, ... up to cap items."""
    out = []
    for k in range(max(map(len, groups), default=0)):
        for g in groups:
            if k < len(g):
                out.append(g[k])
                if len(out) >= cap:
                    return out
    return out


def _weave(base, extra, at):
    """Keep base[:at], then alternate extra / rest of base."""
    out = list(base[:at])
    rest = base[at:]
    for k in range(max(len(rest), len(extra))):
        out += extra[k:k + 1] + rest[k:k + 1]
    return out


def _uniq(base, items, cap):
    """Drop items equal to base or repeated (by repr); stop at cap."""
    out = []
    seen = set()
    for x in items:
        try:
            if x == base:
                continue
            key = repr(x)
        except Exception:
            continue
        if key in seen:
            continue
        seen.add(key)
        out.append(x)
        if len(out) >= cap:
            break
    return out


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _mk(v, items):
    return tuple(items) if isinstance(v, tuple) else list(items)


def _other(v, items):
    return list(items) if isinstance(v, tuple) else tuple(items)


def _with(L, i, x):
    t = list(L)
    t[i] = x
    return t


def _replace(e, c, val):
    return _mk(e, _with(e, c, val))


def _swapped(L, i, j):
    t = list(L)
    t[i], t[j] = t[j], t[i]
    return t


def _bump(a, i, d):
    b = list(a)
    b[i] += d
    return b


def _tr(a, i, j, d):
    b = list(a)
    b[i] -= d
    b[j] += d
    return b


def _chunk(flat, sizes):
    out, pos = [], 0
    for sz in sizes:
        out.append(flat[pos:pos + sz])
        pos += sz
    return out


def _pm(v, ds):
    return [x for d in ds for x in (v + d, v - d)]


# ---------- string / number text helpers ----------

def _put(s, m, t):
    return s[:m.start()] + t + s[m.end():]


def _resub(s, ms, f):
    for m in reversed(ms):
        s = _put(s, m, f(m.group()))
    return s


def _swap(s, a, b):
    return s[:a.start()] + b.group() + s[a.end():b.start()] + a.group() + s[b.end():]


def _num_sub(s, m, new, pad):
    t = str(new)
    if pad and new >= 0 and len(t) < len(m.group()):
        t = t.zfill(len(m.group()))
    return _put(s, m, t)


def _shift(s, d, w):
    """Add d to the first (w=0), last (w=1) or every (w=2) number in s."""
    ms = list(re.finditer(r'\d+', s))
    for m in reversed(ms[:1] if w == 0 else ms[-1:] if w == 1 else ms):
        s = _num_sub(s, m, int(m.group()) + d, True)
    return s


def _cn_num(n):
    if n < 0:
        return "負" + _cn_num(-n)
    if n < 10:
        return _CN[n]
    if n < 100:
        t, o = divmod(n, 10)
        return ("" if t == 1 else _CN[t]) + "十" + (_CN[o] if o else "")
    if n < 1000:
        h, r = divmod(n, 100)
        if r == 0:
            return _CN[h] + "百"
        if r < 10:
            return _CN[h] + "百零" + _CN[r]
        t, o = divmod(r, 10)
        return _CN[h] + "百" + _CN[t] + "十" + (_CN[o] if o else "")
    return str(n)


def _cn_parse(t):
    """Return (value, positional) for a run of Chinese numerals."""
    if "十" not in t and "百" not in t:
        r = 0
        for ch in t:
            r = r * 10 + _CNDIG[ch]
        return r, len(t) > 1
    total = num = 0
    for ch in t:
        if ch in "十百":
            total += (num or 1) * (10 if ch == "十" else 100)
            num = 0
        else:
            num = _CNDIG[ch]
    return total + num, False


def _cn_render(n, positional, width, zero):
    if positional:
        return "".join(zero if ch == "0" else _CN[int(ch)] for ch in str(n).zfill(width))
    return _cn_num(n)


def _cn_muts(s):
    out = []
    for m in list(_CNRUN.finditer(s))[:3]:
        t = m.group()
        val, pos = _cn_parse(t)
        zero = "〇" if "〇" in t else "零"

        def r(n):
            return _put(s, m, _cn_render(n, pos, len(t), zero))

        out += [r(val + 1), _put(s, m, str(val))]
        if val >= 1:
            out.append(r(val - 1))
        out.append(r(val + 10))
        if len(t) >= 2:
            out += [_put(s, m, t[1:]), _put(s, m, t[:-1])]
        out.append(_put(s, m, str(val).zfill(2)))
    return out


# ---------- time / row shifting ----------

def _tshift(s, d):
    def rep(m):
        h, mi = divmod(max(int(m.group(1)) * 60 + int(m.group(2)) + d, 0), 60)
        hs = str(h).zfill(2) if len(m.group(1)) == 2 else str(h)
        return hs + ":" + str(mi).zfill(2)
    return _TRE.sub(rep, s)


def _rowshift(e, d):
    if isinstance(e, bool):
        return e
    if _is_int(e):
        return e + d
    if isinstance(e, str):
        return _tshift(e, d)
    if isinstance(e, (list, tuple)):
        return _mk(e, [_rowshift(x, d) for x in e])
    return e


def _rowwidth(e):
    nums = []

    def walk(x):
        if isinstance(x, bool):
            return
        if _is_int(x):
            nums.append(x)
        elif isinstance(x, str):
            nums.extend(int(h) * 60 + int(m) for h, m in _TRE.findall(x))
        elif isinstance(x, (list, tuple)):
            for y in x:
                walk(y)

    walk(e)
    w = max(nums) - min(nums) if len(nums) >= 2 else 0
    return w if w > 0 else 30


def _rowshift_cands(v, L):
    n = len(L)
    if not n or not any(isinstance(e, (str, list, tuple)) for e in L):
        return []
    if _rowshift(L[-1], 1) == L[-1]:
        return []
    w = _rowwidth(L[-1])
    c = []

    def put(i, d):
        c.append(_mk(v, _with(L, i, _rowshift(L[i], d))))

    def put_all(d):
        c.append(_mk(v, [_rowshift(e, d) for e in L]))

    put(n - 1, 1)
    put(n - 1, -1)
    if n >= 3:
        put(1, -1)
    put(n - 1, w)
    if w != 1:
        put(n - 1, -w)
    put(n - 1, 30)
    put(n - 1, -30)
    put_all(30)
    put(n - 1, 60)
    if n >= 3:
        put(1, 1)
    put_all(w)
    return c


# ---------- order-aware extras: overlap / out-of-order / end-not-after-start ----------

def _is_tstr(x):
    return isinstance(x, str) and bool(_TRE.search(x))


def _timey(e):
    """A row that looks like a time slot: a time string, or a row with times / two ints."""
    if isinstance(e, str):
        return _is_tstr(e)
    if isinstance(e, (list, tuple)):
        return any(_is_tstr(x) for x in e) or sum(1 for x in e if _is_int(x)) >= 2
    return False


def _first_time(e):
    if isinstance(e, bool):
        return None
    if _is_int(e):
        return e
    if isinstance(e, str):
        m = _TRE.search(e)
        return int(m.group(1)) * 60 + int(m.group(2)) if m else None
    if isinstance(e, (list, tuple)):
        for x in e:
            t = _first_time(x)
            if t is not None:
                return t
    return None


def _row_inner(e):
    """Inside one row: [end := start, start and end swapped]."""
    out = []
    if isinstance(e, str):
        ms = list(_TRE.finditer(e))
        if len(ms) >= 2:
            a, b = ms[0], ms[-1]
            out.append(_put(e, b, a.group()))
            out.append(_swap(e, a, b))
        return out
    if isinstance(e, (list, tuple)):
        idx = [i for i, x in enumerate(e) if _is_int(x) or _is_tstr(x)]
        if not idx:
            return out
        i = idx[0]
        same = [k for k in idx if isinstance(e[k], str) == isinstance(e[i], str)]
        if len(same) >= 2:
            j = same[1]
            out.append(_replace(e, j, e[i]))
            out.append(_mk(e, _swapped(e, i, j)))
        elif isinstance(e[i], str):
            out += [_replace(e, i, y) for y in _row_inner(e[i])]
    return out


def _order_cands(v, L):
    """Rows that keep their shape but overlap, repeat, go out of order or end before start."""
    n = len(L)
    if n == 0 or not all(_timey(e) for e in L):
        return []
    out = []
    late = []
    if n >= 2:
        ts = [_first_time(e) for e in L]
        if all(t is not None for t in ts):
            gaps = [ts[i] - ts[i - 1] for i in range(1, n)]
            i = gaps.index(max(gaps)) + 1
            pos = [g for g in gaps if g > 0]
            single = isinstance(L[i], str) and len(_TRE.findall(L[i])) < 2
            w = (min(pos) if pos else 30) if single else _rowwidth(L[i])
            out.append(_mk(v, _with(L, i, _rowshift(L[i], -w))))
        late.append(_mk(v, _with(L, 1, L[0])))
    if n >= 3:
        out.append(_mk(v, _swapped(L, 1, 2)))
    inner = [_mk(v, _with(L, 0, y)) for y in _row_inner(L[0])]
    out += inner[:1] + late + inner[1:]
    return _uniq(v, out, 6)


def _strs_order(v, L, oc):
    """_cur_strs, but for time rows the name-list-only ideas give their seats to order ideas."""
    base = _cur_strs(v, L)
    if not oc:
        return base
    n = len(L)
    sep = next((sp for sp in _SEPS if any(sp in e for e in L)), "、")
    junk = [_mk(v, L + [""])]
    if n >= 2:
        junk += [_mk(v, [L[0] + sep + L[1]] + L[2:]), _mk(v, [sep.join(L)])]
    new = list(oc[:3])
    out = []
    for x in base:
        if new and any(x == j for j in junk):
            out.append(new.pop(0))
        else:
            out.append(x)
    return out


def _insert(base, extra, at):
    out = list(base)
    out[at:at] = list(extra)
    return out


# ---------- broad mutation pools (used as fallback and for deep values) ----------

def _int_muts(v):
    return [v + 1, v - 1, 0, -v, v + 2, v - 2, v * 2, v // 2, v + 10, v - 10,
            -1, 1, v + 5, v - 5, v + 100, v - 100, v * 10, v + 3, v - 3,
            v + 0.5, v - 0.5, str(v), None, True, False,
            v + 1000, v - 1000, 1000000000, -1000000000, v * 3, -v - 1,
            *_pm(v, (30, 60, 15, 20, 50, 4, 7, 9, 11, 99, 101, 999, 1001)), v * 100,
            (v // 10) * 10, (v // 10) * 10 + 10, (v // 100) * 100, (v // 100) * 100 + 100,
            (v // 5) * 5, (v // 5) * 5 + 5,
            2, 3, 10, 100, 1000, 9999, 10000, 99999, 100000, 2147483648, -2147483648, 2 ** 63,
            float(v) + 1.0, float(v) - 1.0, v + 0.1, v * 1.5, [v], (v,), [], "",
            *_pm(v, (12, 24, 6, 8, 25, 200, 500, 10000, *range(13, 41)))]


def _bool_muts(v):
    return [not v, None, 0, 1, 2, -1, str(v), str(not v), str(v).lower(), "",
            [], [v], (v,), "yes", "no", 0.5, "1", "0"]


def _none_muts():
    return [0, False, "", [], (), "None", "null", 1, -1, True, " ", 0.0,
            [None], (None,), "0", 2]


def _float_muts(v):
    if v != v or v in (float('inf'), -float('inf')):
        return [0.0, 0, None, 1.0, -1.0, ""]
    return [v + 1, v - 1, v + 0.5, v - 0.5, v + 0.1, v - 0.1, v + 0.01, v - 0.01,
            0.0, -v, v * 2, v / 2, round(v), math.floor(v), math.ceil(v), v * 10, v / 10,
            round(v, 1), round(v, 2), None, str(v), v + 10, v - 10, v + 100, v - 100,
            float('inf'), -1.0, 1.0, 0, int(v) + 1, v + 1e-9, v * 1.5]


def _width_muts(s, ms):
    out = []
    for m in ms:
        g = m.group()
        base = str(int(g))
        cands = [base, base.zfill(len(g) + 1), base.zfill(2), base.zfill(3), base.zfill(4),
                 base.zfill(len(g) + 2)]
        if len(g) > 1:
            cands.append(base.zfill(len(g) - 1))
        out += [_put(s, m, t) for t in cands + ["+" + g, " " + g]]
    if len(ms) > 1:
        out.append(_resub(s, ms, lambda g: str(int(g))))
        out.append(_resub(s, ms, lambda g: g.zfill(len(g) + 1)))
    return out


def _str_muts(s):
    ms = list(re.finditer(r'\d+', s))[:10]
    # g1: number edits
    g1 = _width_muts(s, ms)
    for d in _DELTAS:
        for m in ms:
            nv = int(m.group()) + d
            g1 += [_num_sub(s, m, nv, True), _num_sub(s, m, nv, False)]
    g1 += [_num_sub(s, m, val, True) for val in _SETS for m in ms]
    if len(ms) > 1:
        g1 += [_shift(s, d, 2) for d in (1, -1, 30, -30, 60, -60)]
        g1.append(_swap(s, ms[0], ms[-1]))
    # g2: whole-string edits
    g2 = ["", " ", s + " ", " " + s, s.upper(), s.lower(), s.swapcase(), s[::-1], s[:-1], s[1:],
          s + s, s + "x", "x" + s, None, s.strip(), s.replace(" ", ""), [s], (s,), 0,
          s + "0", "0" + s, s[:1], s[-1:], s.title(), "-" + s, s + "\n", "x", "0", "a",
          s * 3, s.capitalize(), s.translate(_FULLW)]
    if ms:
        g2.append(s.translate(str.maketrans("0123456789", "〇一二三四五六七八九")))
        g2.append(s.translate(str.maketrans("0123456789", _CN)))
        g2 += [_put(s, m, _cn_num(int(m.group()))) for m in ms[:3]]
        g2 += [re.sub(r'\d+', '', s), re.sub(r'\D+', '', s)]
    g2 += _safe(_row_inner, s)
    for conv in (int, float):
        try:
            g2.append(conv(s))
        except Exception:
            pass
    for sep in (":", "-", ",", "/", " ", "~", "|", ";", ".", "：", "、", "_", "，"):
        if sep in s:
            parts = s.split(sep)
            g2 += [sep.join(parts[::-1]), sep.join(parts[1:]), sep.join(parts[:-1]),
                   s.replace(sep, "")]
            g2 += [s.replace(sep, o) for o in (":", "-", "/", " ", ",") if o != sep]
            g2 += [s.replace(sep, sep + sep), parts]
    # g3: single-character edits
    g3 = []
    for i, c in enumerate(s[:24]):
        oc = ord(c)
        g3.append(s[:i] + s[i + 1:])
        if oc < 0x10FFFF:
            g3.append(s[:i] + chr(oc + 1) + s[i + 1:])
        if i + 1 < len(s):
            g3.append(s[:i] + s[i + 1] + s[i] + s[i + 2:])
        g3 += [s[:i] + c + s[i:], s[:i] + chr(max(oc - 1, 32)) + s[i + 1:]]
    return _rr([g1, _safe(_cn_muts, s), g2, g3], 700)


def _num_list_variants(a, lenok):
    a = list(a)
    n = len(a)
    if n == 0:
        return [[0], [1], [-1]] if lenok else []
    pairs = [p for i in range(n - 1) for p in ((i, i + 1), (i + 1, i))]
    pairs += [(i, j) for i in range(n) for j in range(n) if abs(i - j) > 1]
    pairs = pairs[:80]

    def tr(d):
        return [_tr(a, i, j, d) for i, j in pairs]

    g2, g4 = [], []
    for i, j in pairs:
        b = a[:]
        b[j] += b[i]
        b[i] = 0
        g2.append(b)
        b = a[:]
        b[j] += b[i] + 1
        b[i] = -1
        g4.append(b)
    total = sum(a)
    q, r = divmod(total, n)
    g5 = [[q] * n,
          [q + 1 if i < r else q for i in range(n)],
          [q + 1 if i >= n - r else q for i in range(n)],
          [q + r] + [q] * (n - 1),
          [q] * (n - 1) + [q + r],
          [total] + [0] * (n - 1),
          [0] * (n - 1) + [total],
          [0] * n,
          [x + 1 for x in a], [x - 1 for x in a], [x * 2 for x in a], [-x for x in a],
          *([x + d for x in a] for d in (10, -10, 30, -30, 60, -60, 100, -100)),
          [total / n] * n]
    for i in range(min(n, 20)):
        g5 += [_bump(a, i, 1), _bump(a, i, -1)]
    g6 = []
    if lenok:
        g6 = [a + [0], [0] + a, a + [1], a[:-1], a[1:]]
        g6 += [a[:i] + [a[i] + a[i + 1]] + a[i + 2:] for i in range(min(n - 1, 20))]
        for i in range(min(n, 20)):
            h = a[i] // 2
            g6 += [a[:i] + [a[i] - 1, 1] + a[i + 1:], a[:i] + [h, a[i] - h] + a[i + 1:],
                   a[:i] + [a[i], 0] + a[i + 1:]]
    g3 = _rr([tr(2), tr(5), tr(10), tr(100), tr(0.5)], 400)
    return _rr([g5, tr(1), g2, g4, g6, g3], 700)


def _str_list_shifts(col):
    return [[_shift(e, d, w) for e in col]
            for d in (1, -1, 30, -30, 2, -2, 10, -10, 60, -60) for w in (2, 0, 1)]


def _column_variants(v, L, n):
    if n == 0:
        return [_mk(v, [0]), _mk(v, [1]), _mk(v, [None]), _mk(v, [""])]
    if all(_is_int(e) for e in L):
        return [_mk(v, b) for b in _num_list_variants(L, True)]
    if all(isinstance(e, str) for e in L):
        return [_mk(v, b) for b in _str_list_shifts(L)]
    if not all(isinstance(e, (list, tuple)) for e in L):
        return []
    m = len(L[0])
    if not m or any(len(e) != m for e in L):
        return []
    groups = []
    for c in range(m):
        col = [e[c] for e in L]
        news = [col[::-1], col[1:] + col[:1], col[-1:] + col[:-1]]
        if all(_is_int(x) for x in col):
            news += _num_list_variants(col, False)
        elif all(isinstance(x, str) for x in col):
            news += _str_list_shifts(col)
        groups.append([_mk(v, [_replace(e, c, p[i]) for i, e in enumerate(L)]) for p in news])
    return _rr(groups, 1200)


def _regroup(v, L):
    n = len(L)
    if n == 0 or not all(isinstance(e, (list, tuple)) for e in L):
        return []
    chunks = [list(e) for e in L]
    flat = [x for c in chunks for x in c]
    out = []
    for i in range(min(n - 1, 30)):
        a, b = chunks[i], chunks[i + 1]
        if a:
            out.append(chunks[:i] + [a[:-1], [a[-1]] + b] + chunks[i + 2:])
        if b:
            out.append(chunks[:i] + [a + [b[0]], b[1:]] + chunks[i + 2:])
        out.append(chunks[:i] + [a + b] + chunks[i + 2:])
    for i in range(min(n, 30)):
        c = chunks[i]
        if len(c) >= 2:
            h = len(c) // 2
            out += [chunks[:i] + [c[:h], c[h:]] + chunks[i + 1:],
                    chunks[:i] + [c[:-1]] + chunks[i + 1:],
                    chunks[:i] + [c[::-1]] + chunks[i + 1:]]
    out += [chunks + [[]], [[]] + chunks, [flat]]
    if n >= 2 and chunks[-1]:
        out.append([chunks[0] + [chunks[-1][0]]] + chunks[1:-1] + [chunks[-1][1:]])
    m = len(flat)
    out += [[flat[j:j + k] for j in range(0, m, k)] for k in range(1, min(m, 12) + 1)]
    for parts in range(1, min(m, 12) + 1):
        q, r = divmod(m, parts)
        for front in (True, False):
            sizes = [q + 1 if ((i < r) if front else (i >= parts - r)) else q
                     for i in range(parts)]
            out.append(_chunk(flat, sizes))
    wrap = tuple if isinstance(L[0], tuple) else list
    return [_mk(v, [wrap(c) for c in t]) for t in out]


def _strlist(v, L):
    n = len(L)
    if n == 0 or not all(isinstance(e, str) for e in L):
        return []
    lists = [L[:i] + [L[i] + sep + L[i + 1]] + L[i + 2:]
             for i in range(min(n - 1, 30)) for sep in ("", "、", " ", ",")]
    for i, e in enumerate(L[:30]):
        if len(e) >= 2:
            h = len(e) // 2
            lists.append(L[:i] + [e[:h], e[h:]] + L[i + 1:])
        for sep in _SEPS:
            if sep in e:
                ps = e.split(sep)
                lists += [L[:i] + ps + L[i + 1:], L[:i] + [p.strip() for p in ps] + L[i + 1:]]
    lists += [L + [""], [""] + L, L + [" "], list(dict.fromkeys(L)), [e + " " for e in L],
              [" " + e for e in L], [e.strip() for e in L], [e for e in L if e.strip()]]
    bare = [sep.join(L) for sep in ("、", ",", " ", "", "\n")]
    lists += [[j] for j in bare]
    return _rr([[_mk(v, x) for x in lists], bare], 400)


def _seq_muts(v, depth):
    L = list(v)
    n = len(L)

    def M(t):
        return _mk(v, t)

    A = [M([]), M(L[::-1]), _other(v, L), None, [v], M(L + L), 0, ""]
    try:
        A.append(M(sorted(L)))
        A.append(M(sorted(L, reverse=True)))
    except Exception:
        pass
    if n == 1:
        A.append(L[0])
    if n:
        A += [M(L[:1]), M(L[-1:])]
    if any(isinstance(e, (list, tuple)) for e in L):
        A.append(M([_other(e, e) if isinstance(e, (list, tuple)) else e for e in L]))
    B = [M(L[:i] + L[i + 1:]) for i in range(min(n, 40))]
    C = [M(_swapped(L, i, i + 1)) for i in range(min(n - 1, 40))]
    if n > 2:
        C += [M(_swapped(L, 0, -1)), M(L[1:] + L[:1]), M(L[-1:] + L[:-1])]
    D = [M(L[:i + 1] + [L[i]] + L[i + 1:]) for i in range(min(n, 30))]
    if n:
        D += [M(L + [x]) for x in _props(L[-1], depth + 1, 8)]
        D += [M([x] + L) for x in _props(L[0], depth + 1, 4)]
    E = _column_variants(v, L, n)
    per = max(6, min(80, 800 // max(n, 1)))
    subs = [_props(L[i], depth + 1, per) for i in range(min(n, 40))]
    F = [M(_with(L, i, sb[k]))
         for k in range(max(map(len, subs), default=0))
         for i, sb in enumerate(subs) if k < len(sb)]
    G = []
    for i in range(min(n - 1, 30)):
        G += [M(_with(L, i + 1, L[i])), M(_with(L, i, L[i + 1]))]
    H = []
    for i in range(min(n - 1, 30)):
        x, y = L[i], L[i + 1]
        if isinstance(x, (list, tuple)) and isinstance(y, (list, tuple)) and len(x) == len(y) >= 2:
            m = len(x)
            H += [M(_with(L, i, _replace(x, m - 1, y[m - 1]))),
                  M(_with(L, i, _replace(x, m - 1, y[0]))),
                  M(_with(L, i + 1, _replace(y, 0, x[0]))),
                  M(_with(L, i + 1, _replace(y, 0, x[m - 1])))]
            H += [M(_with(L, i, _replace(x, c, y[c]))) for c in range(m)]
    return _rr([A, E, _safe(_rowshift_cands, v, L) + _safe(_order_cands, v, L), B, C, F, H, D, G,
                _safe(_regroup, v, L), _safe(_strlist, v, L)], 3000)


def _props(v, depth, cap):
    try:
        if isinstance(v, bool):
            raw = _bool_muts(v)
        elif isinstance(v, int):
            raw = _int_muts(v)
        elif isinstance(v, float):
            raw = _float_muts(v)
        elif isinstance(v, str):
            raw = _str_muts(v)
        elif v is None:
            raw = _none_muts()
        elif isinstance(v, (list, tuple)):
            raw = _seq_muts(v, depth) if depth < 5 else [_mk(v, []), None]
        else:
            raw = [None, 0, "", []]
    except Exception:
        raw = [None, 0, "", []]
    return _uniq(v, raw, cap)


# ---------- prioritized proposals (best ones first, so the first 20 count) ----------

def _cur_int(v):
    return [v + 1, v - 1, -v if v else -1, 0, v + 10, v - 10, v * 10 if v else 10, v + 0.5,
            1000000000, -1, v * 2, v + 100, v - 100, v // 2, v + 5, v - 5, -(1000000000), 1,
            v + 1000, -10, v + 2, v - 2, v + 30, v + 60]


def _time_cands(s):
    lt = list(_TRE.finditer(s))
    if not lt:
        return []

    def last(d):
        return _put(s, lt[-1], _tshift(lt[-1].group(), d))

    tc = [_tshift(s, 30)]
    if len(lt) >= 2:
        # end := start (end no longer after start), start untouched
        tc += [last(30), _put(s, lt[-1], lt[0].group())]
    tc += [_tshift(s, -30), _tshift(s, 60)]
    if len(lt) >= 2:
        # start and end swapped (end before start)
        tc += [_swap(s, lt[0], lt[-1]), last(-30)]
    return tc


def _cur_str(s):
    ms = list(re.finditer(r'\d+', s))[:8]
    if not ms:
        base = [s + " ", s[:-1], "", s[1:], s + s, " " + s, s + "x"]
        if len(s) >= 2:
            base.append(s[1] + s[0] + s[2:])
        if len(s) >= 3:
            h = len(s) // 2
            base += [s[:h] + s[h + 1:], s[:h] + s[h] + s[h:]]
        base += [s.upper(), s.lower(), s[::-1], s + "\n", None, "x", s.strip(),
                 s.replace(" ", ""), "　" + s]
        return _rr([_safe(_cn_muts, s), base], 200)
    m0, ml = ms[0], ms[-1]
    g0 = m0.group()
    i0 = int(g0)
    multi = len(ms) > 1
    two = len(_TRE.findall(s)) >= 2
    c = [_num_sub(s, m0, i0 + 1, True)]
    if multi:
        c += [_num_sub(s, ml, int(ml.group()) + 1, True), _shift(s, 1, 2)]
    if str(i0) != g0:
        c.append(_put(s, m0, str(i0)))
    c.append(_put(s, m0, g0.zfill(len(g0) + 1)))
    if len(ms) >= 4 and len(ms) % 2 == 0:
        mh = ms[len(ms) // 2]
        t = _num_sub(s, mh, int(mh.group()) + 1, True)
        c.append(t)
        if len(t) == len(s):
            c.append(_num_sub(t, m0, i0 + 1, True))
    c.append(_num_sub(s, m0, i0 - 1, True))
    if multi:
        c += [_num_sub(s, ml, int(ml.group()) - 1, True), _resub(s, ms, lambda g: str(int(g)))]
    c += [s[1:], s[:-1], s + " "]
    late = []
    if two:
        # for start-end time strings these two give their seats to the order ideas
        late.append(_put(s, m0, _cn_num(i0)))
    else:
        c.append(_put(s, m0, _cn_num(i0)))
    c.append(s.translate(_FULLW))
    if multi:
        if two:
            late.append(_swap(s, m0, ml))
        else:
            c.append(_swap(s, m0, ml))
    c += [_num_sub(s, m0, 0, True), _put(s, m0, " " + g0), _num_sub(s, m0, i0 + 10, True),
          _num_sub(s, m0, i0 + 100, True), "", " " + s, re.sub(r'\D+', '', s), s.upper(),
          s.lower(), _shift(s, -1, 2)]
    c += late
    return _weave(c, _safe(_time_cands, s), 3) + _safe(_cn_muts, s)[:3]


def _cur_ints(v, L):
    a = L[:]
    n = len(a)

    def M(t):
        return _mk(v, t)

    c = []
    if n >= 2:
        c.append(M(_tr(a, 0, 1, 1)))
    c += [M(a + [0]), M(_bump(a, 0, 1))]
    if n >= 2:
        c += [M([-1, a[1] + (a[0] + 1)] + a[2:]), M(_tr(a, n - 1, 0, 1))]
    else:
        c.append(M([-a[0] if a[0] else -1]))
    c.append(M(a[::-1]))
    c.append(M(_tr(a, 0, 1, 0.5)) if n >= 2 else M([a[0] + 0.5]))
    c += [M([x + 1 for x in a]), _other(v, a)]
    total = sum(a)
    q, r = divmod(total, n)
    c += [M([q + 1 if i >= n - r else q for i in range(n)]),
          M([q + 1 if i < r else q for i in range(n)]),
          M([total] + [0] * (n - 1)),
          M(_bump(a, -1, 1)), M(_bump(a, -1, -1)),
          M(a[:-1] + [a[-1] - 1, 1])]
    if n >= 2:
        c.append(M([a[0] + a[1]] + a[2:]))
    if n >= 3:
        c.append(M(_tr(a, 1, 2, 1)))
    c += [M(sorted(a)), M(sorted(a, reverse=True))]
    if n >= 2:
        c.append(M(_tr(a, 0, 1, 10)))
    c += [M(a[:-1]), M(_bump(a, 0, -1)), M([]), M([0] + a)]
    if n >= 2:
        c += [M(_tr(a, 1, 0, 1)), M(_tr(a, 0, n - 1, 1))]
    c += [M([x * 2 for x in a]), M([x - 1 for x in a])]
    if n >= 2:
        c.append(M(_with(a, 1, a[0])))
    if n >= 3:
        c.append(M(_swapped(a, 1, 2)))
    return c


def _cur_strs(v, L):
    n = len(L)

    def M(t):
        return _mk(v, t)

    c = []
    i = next((i for i in range(n - 1) if L[i] != L[i + 1]), None)
    if i is not None:
        c.append(M(_swapped(L, i, i + 1)))
    c.append(M(L[:-1]))
    s0 = _uniq(L[0], _cur_str(L[0]), 8)
    sl = _uniq(L[-1], _cur_str(L[-1]), 8)
    if s0:
        c.append(M([s0[0]] + L[1:]))
    c.append(M(L + [L[-1]]))
    sep = next((sp for sp in _SEPS if any(sp in e for e in L)), "、")
    if n >= 2:
        c.append(M([L[0] + sep + L[1]] + L[2:]))
    c.append(M(L + [""]))
    split = next(((i, sp) for i in range(n) for sp in _SEPS if sp in L[i]), None)
    if split:
        i, sp = split
        c.append(M(L[:i] + L[i].split(sp) + L[i + 1:]))
    if any(re.search(r'\d', e) for e in L):
        c.append(M([_shift(e, 1, 2) for e in L]))
    if sl and n >= 2:
        c.append(M(L[:-1] + [sl[0]]))
    c += [M(L[::-1]), _other(v, L)]
    if n >= 2:
        c.append(M([sep.join(L)]))
    c.append(M(L[1:]))
    for k in range(1, 5):
        if k < len(s0):
            c.append(M([s0[k]] + L[1:]))
        if k < len(sl) and n >= 2:
            c.append(M(L[:-1] + [sl[k]]))
    c += [M(sorted(L)), M(list(dict.fromkeys(L)))]
    if n >= 2:
        c.append(M([L[0], L[0]] + L[2:]))
    return c + [M([e + " " for e in L]), M([])]


def _cur_nested(v, L, depth):
    n = len(L)
    chunks = [list(e) for e in L]
    wrap = tuple if isinstance(L[0], tuple) else list

    def W(cs):
        return _mk(v, [wrap(x) for x in cs])

    def cp():
        return [x[:] for x in chunks]

    c = []
    m = len(chunks[0])
    if m >= 1 and all(len(e) == m and all(_is_int(x) for x in e) for e in chunks):
        # rectangular grid of integers
        def bump(r, k, d):
            b = cp()
            b[r][k] += d
            return W(b)

        def inc(d):
            return W([[x + d for x in e] for e in chunks])

        c += [W([[x + 1 for x in chunks[0]]] + chunks[1:]), bump(0, -1, 1), bump(0, 0, -1)]
        if n >= 2:
            b = cp()
            b[1][0] = b[0][-1] - 1
            c += [W(b), W([chunks[1], chunks[0]] + chunks[2:])]
        c.append(inc(1))
        if m >= 2:
            c.append(W([chunks[0][::-1]] + chunks[1:]))
        c += [W(chunks[:-1]), W([chunks[0]] + chunks), _other(v, L),
              _mk(v, [_other(e, e) for e in L]), bump(-1, -1, 1)]
        if m >= 2:
            b = cp()
            b[0][-1] = b[0][0]
            c.append(W(b))
        c += [inc(30), inc(60)]
        if m >= 2:
            last = chunks[-1]
            d = last[-1] - last[0]
            c.append(W(chunks + [[x + (d or 1) for x in last]]))
        return c + [bump(0, 0, 1), _mk(v, []), bump(0, -1, -1), inc(-1)]
    # ragged groups (ints or strings): regrouping variants
    flat = [x for e in chunks for x in e]
    N = len(flat)
    k = max(len(e) for e in chunks)
    if n >= 2 and chunks[0]:
        c.append(W([chunks[0][:-1], [chunks[0][-1]] + chunks[1]] + chunks[2:]))
    q, r = divmod(N, n)
    c += [W(_chunk(flat, [q + 1 if i < r else q for i in range(n)])),
          W(_chunk(flat, [q + 1 if i >= n - r else q for i in range(n)])),
          W(_chunk(flat, [len(e) for e in chunks][::-1]))]
    if n >= 2 and chunks[1]:
        c.append(W([chunks[0] + [chunks[1][0]], chunks[1][1:]] + chunks[2:]))
    if n >= 2:
        c.append(W([chunks[0] + chunks[1]] + chunks[2:]))
    if len(chunks[0]) >= 2:
        h = len(chunks[0]) // 2
        c.append(W([chunks[0][:h], chunks[0][h:]] + chunks[1:]))
    c += [W(chunks + [[]]), W([flat])]
    if len(chunks[0]) >= 2:
        c.append(W([chunks[0][::-1]] + chunks[1:]))
    if n >= 2 and chunks[0] and chunks[1]:
        t = cp()
        t[0][-1], t[1][0] = t[1][0], t[0][-1]
        c.append(W(t))
    if chunks[-1]:
        c.append(W(chunks[:-1] + [chunks[-1][:-1]]))
    if len(chunks[0]) >= 2:
        t = cp()
        t[0][1] = t[0][0]
        c.append(W(t))
    if chunks[0]:
        c += [W([[mu] + chunks[0][1:]] + chunks[1:])
              for mu in _uniq(chunks[0][0], _curated(chunks[0][0], depth + 1), 2)]
    c += [_other(v, L), _mk(v, [_other(e, e) for e in L])]
    if k > 1:
        c.append(W([flat[j:j + k - 1] for j in range(0, N, k - 1)]))
    if k >= 1:
        c.append(W([flat[j:j + k + 1] for j in range(0, N, k + 1)]))
    if n >= 2:
        c.append(W([chunks[1], chunks[0]] + chunks[2:]))
    c.append(W(chunks[:-1]))
    if chunks[-1]:
        c += [W(chunks[:-1] + [chunks[-1][:-1] + [mu]])
              for mu in _uniq(chunks[-1][-1], _curated(chunks[-1][-1], depth + 1), 1)]
    return c + [W([[x] for x in flat])]


def _cur_generic(v, L, depth):
    n = len(L)

    def M(t):
        return _mk(v, t)

    struct = []
    i = next((i for i in range(n - 1) if L[i] != L[i + 1]), None)
    if i is not None:
        struct.append(M(_swapped(L, i, i + 1)))
    struct += [M(L[:-1]), M(L + L[-1:]), M(L[::-1]), _other(v, L), M([]), M(L[1:])]
    e0 = _uniq(L[0], _curated(L[0], depth + 1), 6)
    el = _uniq(L[-1], _curated(L[-1], depth + 1), 6) if n > 1 else []
    elem = []
    for kk in range(6):
        if kk < len(e0):
            elem.append(M(_with(L, 0, e0[kk])))
        if kk < len(el):
            elem.append(M(_with(L, -1, el[kk])))
    mid = [M(_with(L, i, x)) for i in range(1, min(n - 1, 8))
           for x in _uniq(L[i], _curated(L[i], depth + 1), 2)]
    return _rr([elem, struct, _safe(_column_variants, v, L, n)[:6], mid], 80)


def _curated(v, depth):
    if depth > 3:
        return _props(v, depth, 12)
    try:
        if isinstance(v, bool):
            return _bool_muts(v)
        if isinstance(v, int):
            return _cur_int(v)
        if isinstance(v, float):
            return _float_muts(v)
        if isinstance(v, str):
            return _cur_str(v)
        if v is None:
            return _none_muts()
        if isinstance(v, (list, tuple)):
            L = list(v)
            if not L:
                return [_mk(v, [0]), _mk(v, [""]), _mk(v, [None]), _other(v, []), None, 0, "",
                        _mk(v, [[]]), _mk(v, [1]), _mk(v, [-1])]
            if all(_is_int(e) for e in L):
                return _cur_ints(v, L)
            rs = _safe(_rowshift_cands, v, L)
            oc = _safe(_order_cands, v, L) if rs else []
            if all(isinstance(e, str) for e in L):
                return _weave(_strs_order(v, L, oc), rs, 6)
            if all(isinstance(e, (list, tuple)) for e in L) and L[0]:
                inner = [x for e in L for x in e]
                if all(_is_int(x) for x in inner):
                    return _insert(_weave(_cur_nested(v, L, depth), rs, 8), oc[:2], 13)
                if all(isinstance(x, str) for x in inner):
                    return _insert(_weave(_cur_nested(v, L, depth), rs, 8), oc[:3], 4)
            return _insert(_weave(_cur_generic(v, L, depth), rs, 6), oc[:3], 8)
    except Exception:
        return []
    return [None, 0, "", []]


def propose_alternatives(value) -> list:
    def stream():
        # Lazy: later sources are only built if earlier ones gave fewer than 20.
        yield from _safe(_curated, value, 0)
        yield from _safe(_props, value, 0, 20)
        yield from _FALLBACK

    return _uniq(value, stream(), 20)

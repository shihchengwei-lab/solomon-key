# Candidate evaluation: generate_inputs

- Candidate source: Claude Code CLI (claude -p)
- Attempts: 2
- Result: passed

## Contract rules

- R1 剛好回傳 n 組，每組是 dict，欄位名跟 schema 的 fields 一模一樣
- R2 每個值都符合格式：整數在範圍內、字只用 alphabet 裡的字、長度在範圍內、tuple 長度對、optional 是 None 或符合
- R3 n 至少 50 時，最外層每個整數欄位的最小值和最大值都要出現；最外層每個 list 或 str 欄位，最短和最長的長度都要出現

## Baseline candidate

- goetia\hunters\vassago_v4.py: passed；錯誤版本揭穿 21/23，正確版本誤判 0，保留題揭穿 14/16

## Attempts

### Attempt 1: failed
- Benchmark: 錯誤版本揭穿 21/23，正確版本誤判 0，保留題揭穿 15/16
- Public benchmark score 21 did not beat the baseline score 21

### Attempt 2: passed
- Benchmark: 錯誤版本揭穿 23/23，正確版本誤判 0，保留題揭穿 15/16
- All checks passed

## Counterexamples

These inputs exposed failures in earlier candidates:

- None

## Refinement without AI

- Size: 6391 → 6375 (accepted)
- Recheck: passed；錯誤版本揭穿 23/23，正確版本誤判 0，保留題揭穿 15/16

## Refinement

- Size: 6375 → 6230 syntax nodes; accepted refinement

## Final candidate

```python
import functools
import math
from collections import deque

_M64 = (1 << 64) - 1
_BIG = 9007199254740992


class _Rng:
    """SplitMix64 — deterministic across Python versions and platforms."""

    def __init__(self, seed):
        try:
            s = int(seed)
        except Exception:
            s = 0
        s = 2 * s if s >= 0 else -2 * s - 1  # zigzag: fold negatives in
        x = 0x6A09E667F3BCC909
        while True:  # absorb the seed 64 bits at a time
            x ^= s & _M64
            x = (x * 0x9E3779B97F4A7C15 + 0x632BE59BD9B4E019) & _M64
            s >>= 64
            if not s:
                break
        self.s = x

    def next64(self):
        self.s = z = (self.s + 0x9E3779B97F4A7C15) & _M64
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _M64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _M64
        return z ^ (z >> 31)

    def below(self, k):
        """Uniform integer in [0, k), by rejection sampling."""
        if k <= 1:
            return 0
        bits = (k - 1).bit_length()
        words = -(-bits // 64)
        while True:
            r = 0
            for _ in range(words):
                r = (r << 64) | self.next64()
            r >>= words * 64 - bits
            if r < k:
                return r

    def randint(self, a, b):
        a, b = min(a, b), max(a, b)
        return a + self.below(b - a + 1)

    def random(self):
        return (self.next64() >> 11) / _BIG

    def choice(self, seq):
        return seq[self.below(len(seq))]

    def shuffle(self, items):
        for i in range(len(items) - 1, 0, -1):
            j = self.below(i + 1)
            items[i], items[j] = items[j], items[i]

    def pick(self, weights):
        """Index chosen with probability proportional to its weight (sum must be > 0)."""
        r = self.below(sum(weights))
        for i, w in enumerate(weights):
            if r < w:
                return i
            r -= w


# int strategies: edge, special, small_lo, small_hi, tiny, uniform, log, round,
#                 float-hostile, huge (beyond 2**53)
_MIXED_INT = (3, 3, 3, 2, 2, 3, 3, 2, 2, 1)
_INT_PROFILES = (
    _MIXED_INT,
    (1, 1, 6, 1, 6, 1, 1, 2, 2, 0),   # small
    (8, 4, 2, 2, 1, 1, 1, 1, 1, 1),   # edge
    (1, 2, 1, 1, 0, 6, 5, 2, 1, 4),   # wide
    (1, 2, 4, 1, 4, 1, 2, 5, 5, 1),   # ratio / divisibility
)
# length strategies: lo, hi, lo+1, hi-1, small, uniform, log
_MIXED_LEN = (2, 2, 2, 2, 3, 3, 2)
_LEN_PROFILES = (
    (3, 1, 3, 1, 6, 1, 1),
    _MIXED_LEN,
    (1, 5, 1, 4, 1, 3, 2),
    (2, 1, 2, 1, 5, 2, 3),
)
_ROUND_MODS = (2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 25, 49, 100, 1000, 1000000)
# numbers whose ratios / percentages are not exact in binary floating point
_FLOATY = (3, 6, 7, 9, 11, 13, 29, 33, 35, 41, 47, 49, 57, 58, 59, 67, 69,
           98, 99, 113, 115, 145, 199, 239, 1001)
# per-field force for rows 0 and 1, then a 1-in-10 chance each of min / max
_FORCE = ('min', 'max') + (None,) * 8
# clock / calendar / formatting landmarks (hours, minutes, seconds, days, digit widths)
_LANDMARKS = (4, 5, 6, 8, 9, 11, 12, 13, 15, 23, 24, 30, 31, 59, 60, 61, 99,
              365, 366, 999, 1439, 1440, 3599, 3600, 9999, 86399, 86400)
# str modes: random, one char, two random chars, first/last char, sorted, runs,
#            separator-heavy, same char at both ends, word/separator tokens
_STR_MODES = (5, 2, 2, 1, 1, 2, 2, 1, 4)
# list modes: random, all equal, few distinct, ascending, descending, one outlier,
#             chained, distinct
_LIST_MODES = (5, 2, 3, 1, 1, 2, 2, 1)

# proportional-tie rows: a fixed share of the rows (row index % 10), driven by a
# separate random stream so every other row stays exactly as before.  In such a
# row one top-level int is set to k * sum(weights) / d, so that several different
# weights get exactly the same fractional share (x.5, x.333...) — the place where
# tie-breaking rules and floating-point arithmetic go wrong.
_TIE_SLOTS = (3, 6, 9)
_TIE_DIVS = (2, 3, 4, 5, 6, 7, 8, 9, 10, 12)


@functools.lru_cache(maxsize=2048)
def _specials(lo, hi):
    """Boundary-ish integers (powers of 2 and 10, their neighbours) inside [lo, hi]."""
    c = {lo, hi, lo + 1, hi - 1, (lo + hi) // 2,
         0, 1, -1, 2, -2, 3, 7, 10, 49, 100, 1000, *_LANDMARKS}
    for k in range(1, 65):
        p = 1 << k
        c |= {p, p - 1, p + 1, -p, -p + 1}
    for k in range(1, 20):
        p = 10 ** k
        c |= {p, p - 1, p + 1, -p}
    return tuple(sorted(v for v in c if lo <= v <= hi)) or (lo,)


@functools.lru_cache(maxsize=512)
def _huge(lo, hi):
    """Integers floats cannot hold exactly (odd values past 2**53) inside [lo, hi]."""
    c = {_BIG + 1, _BIG + 3, _BIG - 1, 3 * _BIG + 1, 10000000000000001, 10 ** 17 + 3,
         10 ** 18 + 1, 2 ** 63 - 1, 2 ** 64 + 1, hi, hi - 1, hi | 1, hi - 2}
    return tuple(sorted(v for v in c if lo <= v <= hi)) or (hi,)


def _clamp(v, lo, hi):
    return min(max(v, lo), hi)


def _copy(v):
    """Deep-copy nested lists/tuples so repeated items never share an object."""
    if isinstance(v, list):
        return [_copy(x) for x in v]
    if isinstance(v, tuple):
        return tuple(_copy(x) for x in v)
    return v


def _try_sort(items, reverse=False):
    try:
        items.sort(reverse=reverse)
    except TypeError:
        pass


def _log_offset(rng, span):
    k = rng.randint(0, span.bit_length())
    return rng.below(min(span, (1 << k) - 1) + 1)


def _split(chars):
    """(separator chars, word chars)."""
    return [c for c in chars if not c.isalnum()], [c for c in chars if c.isalnum()]


def _tok_stats(s):
    """(number of alphanumeric runs, number of non-alphanumeric chars)."""
    toks = seps = 0
    prev = False
    for c in s:
        a = c.isalnum()
        toks += a and not prev
        seps += not a
        prev = a
    return toks, seps


def _is(spec, kind):
    return isinstance(spec, dict) and spec.get('type') == kind


class _Ctx:
    """Per-row generation style: weight profiles, reuse rate, None rate, value pools."""

    def __init__(self, rng):
        self.rng = rng
        self.ip = rng.choice(_INT_PROFILES)
        self.lp = rng.choice(_LEN_PROFILES)
        self.reuse = rng.choice((0.0, 0.15, 0.35, 0.6))
        self.none_p = rng.choice((0.0, 0.0, 0.1, 0.25, 0.5, 1.0))
        self.pool = deque(maxlen=32)    # recent ints, lengths and sums
        self.spool = deque(maxlen=16)   # recent strs

    def reusing(self):
        return self.reuse > 0 and self.rng.random() < self.reuse


# ---------- int ----------

def _int_bounds(spec):
    lo, hi = spec.get('min'), spec.get('max')
    if lo is None and hi is None:
        lo, hi = -1000, 1000
    elif lo is None:
        lo = int(hi) - 1000
    elif hi is None:
        hi = int(lo) + 1000
    lo, hi = sorted((int(lo), int(hi)))
    return lo, hi


def _fresh_int(lo, hi, ctx):
    rng = ctx.rng
    s = rng.pick(ctx.ip if rng.below(5) else _MIXED_INT)
    span = hi - lo
    if s == 9:                       # huge: past float precision (else fall back to log)
        if hi > _BIG:
            v = (rng.choice(_huge(lo, hi)) if rng.below(3)
                 else rng.randint(max(lo, _BIG), hi) | 1)
            return _clamp(v, lo, hi)
        s = 6
    if s == 0:                       # edge
        v = rng.choice((lo, hi, lo + 1, hi - 1))
    elif s == 1:                     # special
        v = rng.choice(_specials(lo, hi))
    elif s in (2, 3):                # near lo / near hi
        d = rng.below(min(span, 16) + 1)
        v = lo + d if s == 2 else hi - d
    elif s == 4:                     # tiny, around zero
        a, b = max(lo, -10), min(hi, 10)
        v = rng.randint(a, b) if a <= b else lo + rng.below(min(span, 10) + 1)
    elif s == 5:                     # uniform
        v = rng.randint(lo, hi)
    elif s == 6:                     # log-scaled distance from either end
        off = _log_offset(rng, span)
        v = lo + off if rng.below(2) else hi - off
    elif s == 8:                     # float-hostile ratios / percentages
        v = rng.choice(_FLOATY) * rng.choice((1, 1, 1, 2, 3, 10, 100))
        if rng.below(4) == 0:
            v = -v
        if not lo <= v <= hi:
            v = -v if lo <= -v <= hi else lo + v % (span + 1)
    else:                            # round multiples
        m = rng.choice(_ROUND_MODS)
        a, b = -(-lo // m), hi // m
        if a > b:
            v = rng.randint(lo, hi)
        elif rng.below(5) >= 3:
            v = m * rng.randint(a, b)
        elif a <= 0 <= b and rng.below(2):
            v = m * rng.randint(max(a, -10), min(b, 20))
        else:
            v = m * rng.randint(a, min(b, a + 20))
    return _clamp(v, lo, hi)


def _gen_int(spec, ctx, force):
    lo, hi = _int_bounds(spec)
    v = None
    if force:
        v = lo if force == 'min' else hi
    elif ctx.pool and ctx.reusing():
        c = [p for p in ctx.pool if lo <= p <= hi]
        if c:
            # tied to an earlier value: equal, off by one, double, half, negated
            p = ctx.rng.choice(c)
            v = _clamp(ctx.rng.choice((p, p, p, p, p + 1, p - 1, p * 2, p // 2, -p)), lo, hi)
    if v is None:
        v = _fresh_int(lo, hi, ctx)
    ctx.pool.append(v)
    return v


# ---------- sizes ----------

def _size_bounds(spec):
    lo = spec.get('min_size')
    lo = 0 if lo is None else max(0, int(lo))
    hi = spec.get('max_size')
    hi = lo + 8 if hi is None else max(lo, int(hi))
    return lo, hi


def _gen_len(lo, hi, ctx, force):
    if force:
        return lo if force == 'min' else hi
    rng = ctx.rng
    if ctx.pool and ctx.reusing() and rng.below(2) == 0:
        # tie this length to an integer already in the row (count == k, k +/- 1 ...)
        c = [p for p in ctx.pool if lo <= p <= hi]
        if c:
            return _clamp(rng.choice(c) + rng.choice((0, 0, 1, -1)), lo, hi)
    s = rng.pick(ctx.lp if rng.below(5) else _MIXED_LEN)
    if s < 4:
        v = (lo, hi, lo + 1, hi - 1)[s]
    elif s == 4:
        v = lo + rng.below(min(hi - lo, 5) + 1)
    elif s == 5:
        v = rng.randint(lo, hi)
    else:
        v = lo + _log_offset(rng, hi - lo)
    return _clamp(v, lo, hi)


# ---------- str ----------

def _tokens(rng, chars, L):
    """Short words joined by separators: 'ab,c,,de, f' — many split points."""
    seps, word = _split(chars)
    if not seps or not word or L < 2:
        return
    main = rng.choice(seps)
    buf = []
    if rng.below(8) == 0:
        buf.append(rng.choice(seps))
    while len(buf) < L:
        for _ in range(1 + rng.below(3)):
            buf.append(rng.choice(word))
        r = rng.below(8)
        if r <= 4:
            buf.append(main)
        elif r == 5:
            buf += [main, main]
        elif r == 6:
            buf.append(rng.choice(seps))
        else:
            buf += [main, rng.choice(seps)]
    s = ''.join(buf[:L])
    if rng.below(3) and not s[-1].isalnum():
        s = s[:-1] + rng.choice(word)
    return s


def _str_body(rng, chars, L, mode):
    def rand(pal, k):
        return ''.join(rng.choice(pal) for _ in range(k))

    if mode == 1:                    # one char repeated
        return rng.choice(chars) * L
    if mode == 5:                    # runs of repeated characters
        parts, k = [], 0
        while k < L:
            r = min(L - k, 1 + rng.below(4))
            parts.append(rng.choice(chars) * r)
            k += r
        return ''.join(parts)
    if mode == 6:                    # separators / punctuation / spaces heavy
        seps, word = _split(chars)
        if seps and word:
            return ''.join(rng.choice(seps) if rng.below(2) else rng.choice(word)
                           for _ in range(L))
        dom = rng.choice(chars)
        return ''.join(dom if rng.below(5) else rng.choice(chars) for _ in range(L))
    if mode == 7:                    # same character at both ends
        c = rng.choice(chars)
        return c * L if L <= 1 else c + rand(chars, L - 2) + c
    if mode == 8:                    # word / separator tokens
        return _tokens(rng, chars, L) or rand(chars, L)
    # random / two chars / first+last / sorted
    if mode == 2:
        pal = (rng.choice(chars), rng.choice(chars))
    elif mode == 3:
        pal = (chars[0], chars[-1])
    else:
        pal = chars
    s = rand(pal, L)
    return ''.join(sorted(s)) if mode == 4 else s


def _gen_str(spec, ctx, force):
    rng = ctx.rng
    chars = list(dict.fromkeys(spec.get('alphabet', '') or ''))
    lo, hi = _size_bounds(spec)
    if not chars:
        return ''
    if force is None and ctx.spool and ctx.reusing():
        cs = set(chars)
        c = [s for s in ctx.spool if lo <= len(s) <= hi and set(s) <= cs]
        if c:
            return rng.choice(c)
    s = _str_body(rng, chars, _gen_len(lo, hi, ctx, force), rng.pick(_STR_MODES))
    ctx.spool.append(s)
    ctx.pool.append(len(s))
    toks, nseps = _tok_stats(s)
    if 0 < nseps < len(s):
        ctx.pool.extend((toks, nseps))
    return s


# ---------- list ----------

def _interval_idx(of):
    """Positions of the int items when `of` is a tuple spec with at least two, else None."""
    if not _is(of, 'tuple'):
        return
    idx = [i for i, it in enumerate(of.get('items') or []) if _is(it, 'int')]
    return idx if len(idx) >= 2 else None


def _chain(of, idx, L, ctx):
    """Interval-like tuples whose ends touch, abut (+1), overlap or share starts."""
    rng = ctx.rng
    a, b = idx[0], idx[1]
    la, ha = _int_bounds(of['items'][a])
    lb, hb = _int_bounds(of['items'][b])
    span = ha - la
    r = rng.below(3)
    if r == 0:
        cur = la + rng.below(min(span, 8) + 1)
    elif r == 1:
        cur = _fresh_int(la, ha, ctx)
    else:
        cur = la + rng.below(span // 2 + 1)
    unit = rng.choice((1, 1, 1, 2, 5, 10, 15, 30, 60))
    out = []
    for _ in range(L):
        vals = list(_gen(of, ctx, None))
        ln = rng.choice((0, 1, 1, 2, 3, 4)) * unit
        if ln == 0 and rng.below(2):
            ln = unit
        vals[a] = _clamp(cur, la, ha)
        vals[b] = _clamp(cur + ln, lb, hb)
        out.append(tuple(vals))
        # the tuple (and its below(3)) is built before choice draws its below(10)
        gap = rng.choice((0, 0, 0, 1, 1, -1, 2, -ln, unit, unit + rng.below(3) * unit))
        cur += ln + gap
    order = rng.below(4)
    if order == 1:
        out.reverse()
    elif order == 2:
        rng.shuffle(out)
    return out


def _build_list(of, L, ctx):
    rng = ctx.rng
    idx = _interval_idx(of)
    if idx and rng.below(2) == 0:
        return _chain(of, idx, L, ctx)
    gen = lambda: _gen(of, ctx, None)
    mode = rng.pick(_LIST_MODES)
    if mode == 1:                    # all equal
        v = gen()
        return [_copy(v) for _ in range(L)]
    if mode == 2:                    # few distinct
        base = [gen() for _ in range(rng.randint(1, 3))]
        return [_copy(rng.choice(base)) for _ in range(L)]
    if mode == 5:                    # one outlier
        base, other = gen(), gen()
        items = [_copy(base) for _ in range(L)]
        items[rng.choice((0, L - 1, rng.below(L)))] = other
        return items
    if mode == 6:                    # chained: heavy reuse of earlier values
        old = ctx.reuse
        ctx.reuse = max(old, 0.7)
        items = [gen() for _ in range(L)]
        ctx.reuse = old
        return items
    if mode == 7:                    # distinct, maybe sorted
        seen, items = set(), []
        for _ in range(4 * L + 8):
            if len(items) >= L:
                break
            x = gen()
            if repr(x) not in seen:
                seen.add(repr(x))
                items.append(x)
        items += [gen() for _ in range(L - len(items))]
        if rng.below(2):
            _try_sort(items, reverse=rng.below(2) == 1)
        return items
    items = [gen() for _ in range(L)]  # random / ascending / descending
    if mode in (3, 4):
        _try_sort(items, reverse=mode == 4)
    return items


def _gen_list(spec, ctx, force):
    of = spec.get('of') or {'type': 'int', 'min': 0, 'max': 10}
    L = _gen_len(*_size_bounds(spec), ctx, force)
    items = _build_list(of, L, ctx) if L else []
    ctx.pool.append(len(items))
    if items and all(type(x) is int for x in items):
        ctx.pool.append(sum(items))
    return items


# ---------- tuple / optional / bool ----------

def _gen_tuple(spec, ctx, force):
    items = list(spec.get('items') or [])
    vals = [_gen(it, ctx, force) for it in items]
    if force is None and len(items) >= 2 and ctx.rng.below(4) == 0:
        m = ctx.rng.below(4)  # all equal, ascending, descending, consecutive
        if all(_is(it, 'int') for it in items):
            cand = ([vals[0]] * len(vals), sorted(vals), sorted(vals, reverse=True),
                    [vals[0] + i for i in range(len(vals))])[m]
            if all(lo <= c <= hi for (lo, hi), c in zip(map(_int_bounds, items), cand)):
                vals = cand
        elif all(it == items[0] for it in items):
            if m in (0, 3):
                vals = [_copy(vals[0]) for _ in vals]
            else:
                _try_sort(vals, reverse=m == 2)
    return tuple(vals)


def _gen_optional(spec, ctx, force):
    if force is None and ctx.rng.random() < ctx.none_p:
        return
    return _gen(spec.get('of') or {}, ctx, force)


def _gen_bool(spec, ctx, force):
    return force == 'max' if force else ctx.rng.below(2) == 1


_GENERATORS = {
    'int': _gen_int,
    'str': _gen_str,
    'list': _gen_list,
    'tuple': _gen_tuple,
    'optional': _gen_optional,
    'bool': _gen_bool,
}


def _gen(spec, ctx, force):
    t = spec.get('type') if isinstance(spec, dict) else None
    g = _GENERATORS.get(t) if isinstance(t, str) else None
    return g(spec, ctx, force) if g else None


# ---------- cross-field relations ----------

def _features(v):
    """Integers a top-level value exposes: itself, lengths, sums, token counts."""
    t = type(v)
    if t is int:
        return [v]
    if t is str:
        return [len(v), *_tok_stats(v)]
    if t is tuple:
        return [x for x in v if type(x) is int]
    if t is not list:
        return []
    f = [len(v)]
    ints = [x for x in v if type(x) is int]
    if ints:
        f += [sum(ints), max(ints), min(ints)]
    tups = [x for x in v if type(x) is tuple]
    for j in range(max(map(len, tups), default=0)):
        col = [x[j] for x in tups if len(x) > j and type(x[j]) is int]
        if col:
            f += [sum(col), max(col)]
    strs = [x for x in v if type(x) is str]
    if strs:
        f += [sum(len(x) for x in strs), sum(_tok_stats(x)[0] for x in strs)]
    return f


def _relate(row, fields, forces, rng):
    """Tie unforced top-level ints to other fields (total == sum, k == token count...)."""
    for name, spec in fields.items():
        if forces[name] is not None or not _is(spec, 'int') or rng.below(2):
            continue
        feats = [x for other in fields if other != name for x in _features(row[other])]
        if not feats:
            continue
        p = rng.choice(feats)
        mult = rng.choice((3, 7, 10, 49, 100))
        c = rng.choice((p, p, p, p - 1, p + 1, 2 * p, p // 2, p * mult, -p))
        lo, hi = _int_bounds(spec)
        if lo <= c <= hi:
            row[name] = c


# ---------- proportional-tie rows ----------

def _weight_cols(v):
    """Int columns of a list value: the list itself, or each all-int tuple position."""
    if type(v) is not list or len(v) < 2:
        return []
    if all(type(x) is int for x in v):
        return [list(v)]
    if not all(type(x) is tuple for x in v):
        return []
    cols = ([x[j] for x in v] for j in range(min(map(len, v))))
    return [col for col in cols if all(type(c) is int for c in col)]


def _tie_total(ws, lo, hi, rng):
    """A total in [lo, hi] equal to k * sum(ws) / d, chosen so that at least two
    different weights get exactly the same non-zero fractional share. None if impossible."""
    W = sum(ws)
    if min(ws) < 0 or W <= 0:
        return
    opts = []
    for d in _TIE_DIVS:
        if W % d:
            continue
        # (remainder, weight) pairs outnumber remainders only when two different
        # weights share a non-zero remainder
        pairs = {(w % d, w) for w in ws if w % d}
        if len(pairs) == len({r for r, _ in pairs}):
            continue
        base = W // d
        kmin, kmax = max(1, -(-lo // base)), hi // base
        if kmin <= kmax:
            opts.append((d, base, kmin, kmax))
    if not opts:
        return
    # half the time the smallest divisor: halves / thirds
    first = opts[0] if rng.below(2) else rng.choice(opts)
    wide = rng.below(4) == 0         # sometimes a large multiple (big totals)
    for d, base, kmin, kmax in [first] + [o for o in opts if o is not first]:
        if wide:
            k = rng.randint(kmin, kmax)
        else:
            k = kmin + rng.below(min(kmax - kmin, 2 * d) + 1)
        for step in range(d + 1):
            for c in (k + step, k - step):
                if kmin <= c <= kmax and math.gcd(c, d) == 1:
                    return c * base


def _tie_row(row, fields, trng):
    """Rewrite one top-level int as a tie-making share of a top-level list's weights.
    The list is kept when it already allows that, otherwise regenerated a few times."""
    ints = [k for k, s in fields.items() if _is(s, 'int')]
    lists = [k for k, s in fields.items() if _is(s, 'list')]
    if not ints or not lists:
        return

    def width(k):
        lo, hi = _int_bounds(fields[k])
        return hi - lo

    if len(ints) > 1 and trng.below(3):
        tname = max(ints, key=width)  # usually the widest-ranged int is the amount shared out
    else:
        tname = trng.choice(ints)
    lname = trng.choice(lists)
    lo, hi = _int_bounds(fields[tname])
    val = row[lname]
    for attempt in range(9):
        cols = _weight_cols(val)
        trng.shuffle(cols)
        for ws in cols:
            t = _tie_total(ws, lo, hi, trng)
            if t is not None:
                row[lname] = val
                row[tname] = t
                return
        if attempt == 8:
            break
        ctx = _Ctx(trng)
        ctx.reuse = 0.0
        if attempt % 3 != 2:
            ctx.ip = _INT_PROFILES[1]    # small weights: sums stay within the total's range
        val = _gen(fields[lname], ctx, None)


def generate_inputs(schema: dict, n: int, seed: int) -> list[dict]:
    try:
        n = int(n)
    except Exception:
        n = 0
    fields = (schema or {}).get('fields') or {} if n > 0 else {}
    rng = _Rng(seed)
    trng = _Rng(seed)                # separate stream for proportional-tie rows
    trng.s ^= 0xA5A5F00DC0FFEE11
    out = []
    for i in range(n):
        ctx = _Ctx(rng)
        row, forces = {}, {}
        for name, spec in fields.items():
            forces[name] = f = _FORCE[i] if i < 2 else _FORCE[rng.below(10)]
            row[name] = _gen(spec, ctx, f)
        if len(fields) >= 2 and rng.below(3) == 0:
            _relate(row, fields, forces, rng)
        if i >= 2 and i % 10 in _TIE_SLOTS:
            # main stream fully consumed above, so all other rows are unchanged
            _tie_row(row, fields, trng)
        out.append(row)
    return out
```

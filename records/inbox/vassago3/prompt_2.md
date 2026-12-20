你是扎岡。下面這段實作已經通過所有檢查。請在不改變行為的前提下，把它改得更短、更好讀。

函式簽名：def generate_inputs(schema: dict, n: int, seed: int) -> list[dict]
用途：瓦沙克的出題器：依照輸入格式 schema 產生 n 組測試輸入，目的是盡量揭穿有錯的實作。schema 長這樣：{'fields': {欄位名: 格式}}。格式有五種：{'type': 'int', 'min': a, 'max': b}（a 到 b 的整數，含兩端）；{'type': 'str', 'alphabet': '可用的字', 'min_size': a, 'max_size': b}；{'type': 'list', 'of': 格式, 'min_size': a, 'max_size': b}；{'type': 'tuple', 'items': [格式, 格式, ...]}（回傳 Python tuple）；{'type': 'optional', 'of': 格式}（None 或符合該格式）。每組輸入是一個 dict，key 就是 fields 的欄位名。seed 是種子，用來讓結果可以重現。
必須遵守的規則：
  R1. 剛好回傳 n 組，每組是 dict，欄位名跟 schema 的 fields 一模一樣
  R2. 每個值都符合格式：整數在範圍內、字只用 alphabet 裡的字、長度在範圍內、tuple 長度對、optional 是 None 或符合
  R3. n 至少 50 時，最外層每個整數欄位的最小值和最大值都要出現；最外層每個 list 或 str 欄位，最短和最長的長度都要出現
範例（輸入 → 正確輸出）：
  {'schema': {'fields': {'x': {'type': 'int', 'min': 5, 'max': 5}}}, 'n': 3, 'seed': 0} → [{'x': 5}, {'x': 5}, {'x': 5}]
  {'schema': {'fields': {'x': {'type': 'int', 'min': 0, 'max': 9}}}, 'n': 0, 'seed': 7} → []
另外還有一個固定題庫評分（你看不到題目）：
  拿 7 份已封印或已鎖定指紋的契約（香火值、功德分配、法會時段、籤詩排版、開放時間、籤號格式化、拆名單）的輸入格式，每份產生「規則數 × 1000」組輸入，去測一批已知的錯誤版本和正確版本。門檻：__GATE__ 個錯誤版本至少揭穿 __MIN__ 個，正確版本一次都不能被誤判，同樣的參數產生兩次要一模一樣。另有保留題只記分、不當門檻。

目前的實作：
```python
import functools
from collections import deque

_M64 = (1 << 64) - 1


class _Rng:
    """SplitMix64 — deterministic across Python versions and platforms."""

    def reseed(self, seed):
        try:
            s = int(seed)
        except Exception:
            s = 0
        s = s * 2 if s >= 0 else -s * 2 - 1  # zigzag: fold negatives in
        x = 0x6A09E667F3BCC909
        while True:  # absorb the seed 64 bits at a time
            x ^= s & _M64
            x = (x * 0x9E3779B97F4A7C15 + 0x632BE59BD9B4E019) & _M64
            s >>= 64
            if not s:
                break
        self.s = x
        return self

    def next64(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & _M64
        z = self.s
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
        if b < a:
            a, b = b, a
        return a + self.below(b - a + 1)

    def random(self):
        return (self.next64() >> 11) * (1.0 / 9007199254740992.0)

    def choice(self, seq):
        return seq[self.below(len(seq))]

    def pick(self, weights):
        """Index chosen with probability proportional to its weight."""
        total = sum(weights)
        if total <= 0:
            return 0
        r = self.below(total)
        for i, w in enumerate(weights):
            if r < w:
                return i
            r -= w
        return len(weights) - 1


# int strategies: edge, special, small_lo, small_hi, tiny, uniform, log, round
_MIXED_INT = (3, 3, 3, 2, 2, 3, 3, 2)
_INT_PROFILES = (
    _MIXED_INT,
    (1, 1, 6, 1, 6, 1, 1, 2),   # small
    (8, 4, 2, 2, 1, 1, 1, 1),   # edge
    (1, 2, 1, 1, 0, 6, 5, 2),   # wide
    (1, 2, 4, 1, 4, 1, 2, 5),   # ratio / divisibility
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
# per-field force for rows 0 and 1, then a 1-in-10 chance each of min / max
_FORCE = ('min', 'max') + (None,) * 8
# clock / calendar / formatting landmarks (hours, minutes, seconds, days, digit widths)
_LANDMARKS = (4, 5, 6, 8, 9, 11, 12, 13, 15, 23, 24, 30, 31, 59, 60, 61, 99,
              365, 366, 999, 1439, 1440, 3599, 3600, 9999, 86399, 86400)


@functools.lru_cache(maxsize=2048)
def _specials(lo, hi):
    """Boundary-ish integers (powers of 2 and 10, their neighbours) inside [lo, hi]."""
    c = {lo, hi, lo + 1, hi - 1, (lo + hi) // 2, 0, 1, -1, 2, -2, 3, 7, 10, 49, 100, 1000}
    c.update(_LANDMARKS)
    for k in range(1, 65):
        p = 1 << k
        c.update((p, p - 1, p + 1, -p, -p + 1))
    for k in range(1, 20):
        p = 10 ** k
        c.update((p, p - 1, p + 1, -p))
    return tuple(sorted(v for v in c if lo <= v <= hi)) or (lo,)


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


class _Ctx:
    """Per-row generation style: weight profiles, reuse rate, None rate, value pools."""

    def setup(self, rng):
        self.rng = rng
        self.ip = rng.choice(_INT_PROFILES)
        self.lp = rng.choice(_LEN_PROFILES)
        self.reuse = rng.choice((0.0, 0.15, 0.35, 0.6))
        self.none_p = rng.choice((0.0, 0.0, 0.1, 0.25, 0.5, 1.0))
        self.pool = deque(maxlen=32)    # recent ints, lengths and sums
        self.spool = deque(maxlen=16)   # recent strs
        return self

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
    if s == 0:    # edge
        v = rng.choice((lo, hi, lo + 1, hi - 1))
    elif s == 1:  # special
        v = rng.choice(_specials(lo, hi))
    elif s == 2:  # near lo
        v = lo + rng.below(min(span, 16) + 1)
    elif s == 3:  # near hi
        v = hi - rng.below(min(span, 16) + 1)
    elif s == 4:  # tiny, around zero
        a, b = max(lo, -10), min(hi, 10)
        v = rng.randint(a, b) if a <= b else lo + rng.below(min(span, 10) + 1)
    elif s == 5:  # uniform
        v = rng.randint(lo, hi)
    elif s == 6:  # log-scaled distance from either end
        off = _log_offset(rng, span)
        v = lo + off if rng.below(2) else hi - off
    else:         # round multiples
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


def _related(rng, p):
    """A value tied to an earlier one: equal, off by one, double, half, negated."""
    t = rng.below(9)
    if t < 4:
        return p
    if t == 4:
        return p + 1
    if t == 5:
        return p - 1
    if t == 6:
        return p * 2
    if t == 7:
        return p // 2
    return -p


def _gen_int(spec, ctx, force):
    lo, hi = _int_bounds(spec)
    v = None
    if force:
        v = lo if force == 'min' else hi
    elif ctx.pool and ctx.reusing():
        c = [p for p in ctx.pool if lo <= p <= hi]
        if c:
            v = _clamp(_related(ctx.rng, ctx.rng.choice(c)), lo, hi)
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


# ---------- str / list / tuple / optional / bool ----------

# random, one char, two random chars, first/last char, sorted, runs, separator-heavy, wrapped
_STR_MODES = (5, 2, 2, 1, 1, 2, 2, 1)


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
    L = _gen_len(lo, hi, ctx, force)
    mode = rng.pick(_STR_MODES)
    if mode == 1:
        s = rng.choice(chars) * L
    elif mode == 5:   # runs of repeated characters
        parts = []
        k = 0
        while k < L:
            r = min(L - k, 1 + rng.below(4))
            parts.append(rng.choice(chars) * r)
            k += r
        s = ''.join(parts)
    elif mode == 6:   # separators / punctuation / spaces heavy
        seps = [c for c in chars if not c.isalnum()]
        word = [c for c in chars if c.isalnum()]
        if seps and word:
            s = ''.join(rng.choice(seps) if rng.below(2) else rng.choice(word)
                        for _ in range(L))
        else:
            dom = rng.choice(chars)
            s = ''.join(dom if rng.below(5) else rng.choice(chars) for _ in range(L))
    elif mode == 7:   # same character at both ends
        c = rng.choice(chars)
        if L <= 1:
            s = c * L
        else:
            s = c + ''.join(rng.choice(chars) for _ in range(L - 2)) + c
    else:
        pal = chars
        if mode == 2:
            pal = (rng.choice(chars), rng.choice(chars))
        elif mode == 3:
            pal = (chars[0], chars[-1])
        s = ''.join(rng.choice(pal) for _ in range(L))
        if mode == 4:
            s = ''.join(sorted(s))
    ctx.spool.append(s)
    ctx.pool.append(len(s))
    return s


# random, all equal, few distinct, ascending, descending, one outlier, chained, distinct
_LIST_MODES = (5, 2, 3, 1, 1, 2, 2, 1)


def _build_list(of, L, ctx):
    rng = ctx.rng
    mode = rng.pick(_LIST_MODES)
    if mode == 1:
        v = _gen(of, ctx, None)
        return [_copy(v) for _ in range(L)]
    if mode == 2:
        base = [_gen(of, ctx, None) for _ in range(rng.randint(1, 3))]
        return [_copy(rng.choice(base)) for _ in range(L)]
    if mode == 5:
        base = _gen(of, ctx, None)
        other = _gen(of, ctx, None)
        items = [_copy(base) for _ in range(L)]
        pos = rng.choice((0, L - 1, rng.below(L)))
        items[pos] = other
        return items
    if mode == 6:
        old = ctx.reuse
        ctx.reuse = max(old, 0.7)
        items = [_gen(of, ctx, None) for _ in range(L)]
        ctx.reuse = old
        return items
    if mode == 7:
        seen = set()
        items = []
        tries = 0
        while len(items) < L and tries < 4 * L + 8:
            tries += 1
            x = _gen(of, ctx, None)
            key = repr(x)
            if key not in seen:
                seen.add(key)
                items.append(x)
        while len(items) < L:
            items.append(_gen(of, ctx, None))
        if rng.below(2):
            _try_sort(items, reverse=rng.below(2) == 1)
        return items
    items = [_gen(of, ctx, None) for _ in range(L)]
    if mode in (3, 4):
        _try_sort(items, reverse=mode == 4)
    return items


def _gen_list(spec, ctx, force):
    of = spec.get('of') or {'type': 'int', 'min': 0, 'max': 10}
    lo, hi = _size_bounds(spec)
    L = _gen_len(lo, hi, ctx, force)
    items = [] if L == 0 else _build_list(of, L, ctx)
    ctx.pool.append(len(items))
    if items and all(type(x) is int for x in items):
        ctx.pool.append(sum(items))
    return items


def _gen_tuple(spec, ctx, force):
    items = list(spec.get('items') or [])
    vals = [_gen(it, ctx, force) for it in items]
    if force is None and len(items) >= 2 and ctx.rng.below(4) == 0:
        m = ctx.rng.below(4)  # all equal, ascending, descending, consecutive
        all_int = all(isinstance(it, dict) and it.get('type') == 'int' for it in items)
        if all(it == items[0] for it in items) and not all_int:
            if m in (0, 3):
                vals = [_copy(vals[0]) for _ in vals]
            else:
                _try_sort(vals, reverse=m == 2)
        elif all_int:
            bounds = [_int_bounds(it) for it in items]
            if m == 0:
                cand = [vals[0]] * len(vals)
            elif m == 1:
                cand = sorted(vals)
            elif m == 2:
                cand = sorted(vals, reverse=True)
            else:
                cand = [vals[0] + i for i in range(len(vals))]
            if all(b[0] <= c <= b[1] for b, c in zip(bounds, cand)):
                vals = cand
    return tuple(vals)


def _gen_optional(spec, ctx, force):
    if force is None and ctx.rng.random() < ctx.none_p:
        return None
    return _gen(spec.get('of') or {}, ctx, force)


def _gen_bool(spec, ctx, force):
    if force:
        return force == 'max'
    return ctx.rng.below(2) == 1


_GENERATORS = {
    'int': _gen_int,
    'str': _gen_str,
    'list': _gen_list,
    'tuple': _gen_tuple,
    'optional': _gen_optional,
    'bool': _gen_bool,
}


def _gen(spec, ctx, force):
    if not isinstance(spec, dict):
        return None
    t = spec.get('type')
    g = _GENERATORS.get(t) if isinstance(t, str) else None
    return g(spec, ctx, force) if g else None


def generate_inputs(schema: dict, n: int, seed: int) -> list[dict]:
    try:
        n = int(n)
    except Exception:
        n = 0
    if n <= 0:
        return []
    fields = (schema or {}).get('fields') or {}
    rng = _Rng().reseed(seed)
    out = []
    for i in range(n):
        ctx = _Ctx().setup(rng)
        out.append({
            name: _gen(spec, ctx, _FORCE[i] if i < 2 else _FORCE[rng.below(10)])
            for name, spec in fields.items()
        })
    return out
```

只回傳一個 ```python 程式碼區塊。
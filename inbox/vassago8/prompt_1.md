你是工匠馬巴斯。請用 Python 寫出下面這個函式的實作。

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
  拿 9 份已封印或已鎖定指紋的契約（香火值、功德分配、法會時段、籤詩排版、開放時間、籤號格式化、拆名單、香油錢、名單去重）的輸入格式，每份只產生「規則數 × 20」組輸入，去測一批已知的錯誤版本和正確版本：輸入要少，但要挑得準。門檻：23 個錯誤版本至少揭穿 20 個，正確版本一次都不能被誤判，同樣的參數產生兩次要一模一樣。另有保留題只記分、不當門檻。

只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用這些內建功能：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。任何名稱或屬性都不准含有連續兩個底線（例如 __name__、__class__），也不准用 global / nonlocal。

只回傳一個 ```python 程式碼區塊，不要解釋。

改良模式：下面是目前已經在用、通過過檢查的版本。請在它的基礎上加強，保留它原本做得到的事，再補上它做不到的；不要整個重寫成別的東西。
```python
import functools
from collections import deque

_M64 = (1 << 64) - 1


class _Rng:
    """SplitMix64 — deterministic across Python versions and platforms."""

    def __init__(self, seed):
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
# str modes: random, one char, two random chars, first/last char, sorted, runs,
#            separator-heavy, same char at both ends
_STR_MODES = (5, 2, 2, 1, 1, 2, 2, 1)
# list modes: random, all equal, few distinct, ascending, descending, one outlier,
#             chained, distinct
_LIST_MODES = (5, 2, 3, 1, 1, 2, 2, 1)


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


def _related(rng, p):
    """A value tied to an earlier one: equal, off by one, double, half, negated."""
    return (p, p, p, p, p + 1, p - 1, p * 2, p // 2, -p)[rng.below(9)]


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

    def rand(pal, k):
        return ''.join(rng.choice(pal) for _ in range(k))

    L = _gen_len(lo, hi, ctx, force)
    mode = rng.pick(_STR_MODES)
    if mode == 1:                    # one char repeated
        s = rng.choice(chars) * L
    elif mode == 5:                  # runs of repeated characters
        parts, k = [], 0
        while k < L:
            r = min(L - k, 1 + rng.below(4))
            parts.append(rng.choice(chars) * r)
            k += r
        s = ''.join(parts)
    elif mode == 6:                  # separators / punctuation / spaces heavy
        seps = [c for c in chars if not c.isalnum()]
        word = [c for c in chars if c.isalnum()]
        if seps and word:
            s = ''.join(rng.choice(seps) if rng.below(2) else rng.choice(word)
                        for _ in range(L))
        else:
            dom = rng.choice(chars)
            s = ''.join(dom if rng.below(5) else rng.choice(chars) for _ in range(L))
    elif mode == 7:                  # same character at both ends
        c = rng.choice(chars)
        s = c * L if L <= 1 else c + rand(chars, L - 2) + c
    else:                            # random / two chars / first+last / sorted
        if mode == 2:
            pal = (rng.choice(chars), rng.choice(chars))
        elif mode == 3:
            pal = (chars[0], chars[-1])
        else:
            pal = chars
        s = rand(pal, L)
        if mode == 4:
            s = ''.join(sorted(s))
    ctx.spool.append(s)
    ctx.pool.append(len(s))
    return s


def _build_list(of, L, ctx):
    rng = ctx.rng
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


def _gen_tuple(spec, ctx, force):
    items = list(spec.get('items') or [])
    vals = [_gen(it, ctx, force) for it in items]
    if force is None and len(items) >= 2 and ctx.rng.below(4) == 0:
        m = ctx.rng.below(4)  # all equal, ascending, descending, consecutive
        if all(isinstance(it, dict) and it.get('type') == 'int' for it in items):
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
    rng = _Rng(seed)
    out = []
    for i in range(n):
        ctx = _Ctx(rng)
        out.append({
            name: _gen(spec, ctx, _FORCE[i] if i < 2 else _FORCE[rng.below(10)])
            for name, spec in fields.items()
        })
    return out
```

現行版本在公開題上沒做到的地方：
- 沒揭穿：merit/float
- 沒揭穿：names/maxsplit
- 沒揭穿：rituals/closed_gap
- 沒揭穿：rituals/touching_kept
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
  拿 5 份已封印契約（香火值、功德分配、法會時段、籤詩排版、開放時間）的輸入格式，每份產生「規則數 × 1000」組輸入，去測一批已知的錯誤版本和正確版本。門檻：8 個錯誤版本全部要揭穿（其中一個是用浮點數算比例分配的版本，舊瓦沙克每條規則試 1000 組抓不到），正確版本一次都不能被誤判，同樣的參數產生兩次要一模一樣。另有保留題只記分、不當門檻。

目前的實作：
```python
import functools

_M64 = (1 << 64) - 1


class _Rng:
    def __init__(self, seed):
        try:
            s = int(seed)
        except Exception:
            s = 0
        s = s * 2 if s >= 0 else -s * 2 - 1
        x = 0x6A09E667F3BCC909
        while True:
            x ^= s & _M64
            x = (x * 0x9E3779B97F4A7C15 + 0x632BE59BD9B4E019) & _M64
            s >>= 64
            if s == 0:
                break
        self.s = x

    def next64(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & _M64
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _M64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _M64
        return z ^ (z >> 31)

    def below(self, k):
        if k <= 1:
            return 0
        bits = (k - 1).bit_length()
        while True:
            r = 0
            got = 0
            while got < bits:
                r = (r << 64) | self.next64()
                got += 64
            r >>= (got - bits)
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


@functools.lru_cache(maxsize=2048)
def _specials(lo, hi):
    c = {lo, hi, lo + 1, hi - 1, (lo + hi) // 2, 0, 1, -1, 2, -2, 3, 7, 10, 49, 100, 1000}
    for k in range(1, 65):
        p = 1 << k
        c.update((p, p - 1, p + 1, -p, -p + 1))
    for k in range(1, 20):
        p = 10 ** k
        c.update((p, p - 1, p + 1, -p))
    out = sorted(v for v in c if lo <= v <= hi)
    return tuple(out) if out else (lo,)


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def _copy(v):
    if isinstance(v, list):
        return [_copy(x) for x in v]
    if isinstance(v, tuple):
        return tuple(_copy(x) for x in v)
    return v


class _Ctx:
    def __init__(self, rng):
        self.rng = rng
        self.ip = rng.choice(_INT_PROFILES)
        self.lp = rng.choice(_LEN_PROFILES)
        self.reuse = rng.choice((0.0, 0.15, 0.35, 0.6))
        self.none_p = rng.choice((0.0, 0.0, 0.1, 0.25, 0.5, 1.0))
        self.pool = []
        self.spool = []


def _int_bounds(spec):
    lo = spec.get('min')
    hi = spec.get('max')
    if lo is None and hi is None:
        lo, hi = -1000, 1000
    elif lo is None:
        hi = int(hi)
        lo = hi - 1000
    elif hi is None:
        lo = int(lo)
        hi = lo + 1000
    lo, hi = int(lo), int(hi)
    if hi < lo:
        lo, hi = hi, lo
    return lo, hi


def _log_offset(rng, span):
    k = rng.randint(0, span.bit_length())
    return rng.below(min(span, (1 << k) - 1) + 1)


def _fresh_int(lo, hi, ctx):
    rng = ctx.rng
    w = ctx.ip if rng.below(5) else _MIXED_INT
    s = rng.pick(w)
    span = hi - lo
    if s == 0:
        v = rng.choice((lo, hi, lo + 1, hi - 1))
    elif s == 1:
        v = rng.choice(_specials(lo, hi))
    elif s == 2:
        v = lo + rng.below(min(span, 16) + 1)
    elif s == 3:
        v = hi - rng.below(min(span, 16) + 1)
    elif s == 4:
        a, b = max(lo, -10), min(hi, 10)
        v = rng.randint(a, b) if a <= b else lo + rng.below(min(span, 10) + 1)
    elif s == 5:
        v = rng.randint(lo, hi)
    elif s == 6:
        off = _log_offset(rng, span)
        v = lo + off if rng.below(2) else hi - off
    else:
        m = rng.choice(_ROUND_MODS)
        a = -((-lo) // m)
        b = hi // m
        if a <= b:
            if rng.below(5) < 3:
                if a <= 0 <= b and rng.below(2):
                    k = rng.randint(max(a, -10), min(b, 20))
                else:
                    k = rng.randint(a, min(b, a + 20))
            else:
                k = rng.randint(a, b)
            v = m * k
        else:
            v = rng.randint(lo, hi)
    return _clamp(v, lo, hi)


def _gen_int(spec, ctx, force):
    lo, hi = _int_bounds(spec)
    rng = ctx.rng
    if force == 'min':
        v = lo
    elif force == 'max':
        v = hi
    else:
        v = None
        if ctx.pool and ctx.reuse > 0 and rng.random() < ctx.reuse:
            c = [p for p in ctx.pool if lo <= p <= hi]
            if c:
                v = _clamp(rng.choice(c) + rng.choice((0, 0, 0, 1, -1)), lo, hi)
        if v is None:
            v = _fresh_int(lo, hi, ctx)
    ctx.pool.append(v)
    if len(ctx.pool) > 32:
        del ctx.pool[0]
    return v


def _size_bounds(spec, default_extra):
    lo = spec.get('min_size')
    hi = spec.get('max_size')
    lo = 0 if lo is None else max(0, int(lo))
    hi = lo + default_extra if hi is None else int(hi)
    if hi < lo:
        hi = lo
    return lo, hi


def _gen_len(lo, hi, ctx, force):
    if force == 'min':
        return lo
    if force == 'max':
        return hi
    rng = ctx.rng
    w = ctx.lp if rng.below(5) else _MIXED_LEN
    s = rng.pick(w)
    span = hi - lo
    if s == 0:
        v = lo
    elif s == 1:
        v = hi
    elif s == 2:
        v = lo + 1
    elif s == 3:
        v = hi - 1
    elif s == 4:
        v = lo + rng.below(min(span, 5) + 1)
    elif s == 5:
        v = rng.randint(lo, hi)
    else:
        v = lo + _log_offset(rng, span)
    return _clamp(v, lo, hi)


def _gen_str(spec, ctx, force):
    rng = ctx.rng
    chars = list(dict.fromkeys(spec.get('alphabet', '') or ''))
    lo, hi = _size_bounds(spec, 8)
    if not chars:
        return ''
    if force is None and ctx.spool and ctx.reuse > 0 and rng.random() < ctx.reuse:
        cs = set(chars)
        c = [s for s in ctx.spool if lo <= len(s) <= hi and set(s) <= cs]
        if c:
            return rng.choice(c)
    L = _gen_len(lo, hi, ctx, force)
    mode = rng.pick((5, 2, 2, 1, 1))
    if mode == 0:
        s = ''.join(rng.choice(chars) for _ in range(L))
    elif mode == 1:
        s = rng.choice(chars) * L
    elif mode == 2:
        sub = (rng.choice(chars), rng.choice(chars))
        s = ''.join(rng.choice(sub) for _ in range(L))
    elif mode == 3:
        sub = (chars[0], chars[-1])
        s = ''.join(rng.choice(sub) for _ in range(L))
    else:
        s = ''.join(sorted(rng.choice(chars) for _ in range(L)))
    ctx.spool.append(s)
    if len(ctx.spool) > 16:
        del ctx.spool[0]
    return s


def _try_sort(items, reverse=False):
    try:
        items.sort(reverse=reverse)
    except TypeError:
        pass
    return items


def _gen_list(spec, ctx, force):
    rng = ctx.rng
    of = spec.get('of') or {'type': 'int', 'min': 0, 'max': 10}
    lo, hi = _size_bounds(spec, 8)
    L = _gen_len(lo, hi, ctx, force)
    if L == 0:
        return []
    mode = rng.pick((5, 2, 3, 1, 1))
    if mode == 1:
        v = _gen(of, ctx, None)
        return [_copy(v) for _ in range(L)]
    if mode == 2:
        k = rng.randint(1, 3)
        base = [_gen(of, ctx, None) for _ in range(k)]
        return [_copy(rng.choice(base)) for _ in range(L)]
    items = [_gen(of, ctx, None) for _ in range(L)]
    if mode == 3:
        _try_sort(items)
    elif mode == 4:
        _try_sort(items, reverse=True)
    return items


def _gen_tuple(spec, ctx, force):
    rng = ctx.rng
    items = list(spec.get('items') or [])
    vals = [_gen(it, ctx, force) for it in items]
    if (force is None and len(items) >= 2
            and all(it == items[0] for it in items) and rng.below(4) == 0):
        m = rng.below(3)
        if m == 0:
            vals = [_copy(vals[0]) for _ in vals]
        elif m == 1:
            _try_sort(vals)
        else:
            _try_sort(vals, reverse=True)
    return tuple(vals)


def _gen(spec, ctx, force):
    if not isinstance(spec, dict):
        return None
    t = spec.get('type')
    if t == 'int':
        return _gen_int(spec, ctx, force)
    if t == 'str':
        return _gen_str(spec, ctx, force)
    if t == 'list':
        return _gen_list(spec, ctx, force)
    if t == 'tuple':
        return _gen_tuple(spec, ctx, force)
    if t == 'optional':
        inner = spec.get('of') or {}
        if force is not None:
            return _gen(inner, ctx, force)
        if ctx.rng.random() < ctx.none_p:
            return None
        return _gen(inner, ctx, None)
    if t == 'bool':
        if force == 'min':
            return False
        if force == 'max':
            return True
        return ctx.rng.below(2) == 1
    return None


def generate_inputs(schema: dict, n: int, seed: int) -> list[dict]:
    try:
        n = int(n)
    except Exception:
        n = 0
    if n <= 0:
        return []
    fields = (schema or {}).get('fields') or {}
    names = list(fields.keys())
    rng = _Rng(seed)
    out = []
    for i in range(n):
        ctx = _Ctx(rng)
        row = {}
        for name in names:
            if i == 0:
                f = 'min'
            elif i == 1:
                f = 'max'
            else:
                r = rng.below(10)
                f = 'min' if r == 0 else ('max' if r == 1 else None)
            row[name] = _gen(fields[name], ctx, f)
        out.append(row)
    return out
```

只回傳一個 ```python 程式碼區塊。
你是工匠馬巴斯。請用 Python 寫出下面這個函式的實作。

函式簽名：def propose_alternatives(value) -> list
用途：凱姆的提案器：value 是某份契約範例裡的「正確答案」（可能是整數、布林、字串、None、或由它們組成的 list / tuple，可以巢狀）。回傳一批『看起來像、但不一樣』的別的答案。凱姆會拿這些答案去試契約的規則：如果某個別的答案也能通過全部規則，就代表契約少寫了規則。所以提案要盡量涵蓋各種『規則可能沒想到』的變化。
必須遵守的規則：
  R1. 回傳一個 list
  R2. 最多 500 個提案
  R3. 每個提案都和原本的 value 不同（用 == 比較）
範例（輸入 → 正確輸出）：
另外還有一個固定題庫評分（你看不到題目）：
  從香火值、功德分配、法會時段、籤號格式化、拆疏文名單五份契約，每次拿掉一條規則，用你的提案去試範例：只要某個提案和範例答案不同、卻能通過剩下的規則，就算揭穿漏洞。五份契約共 22 個「拿掉一條規則」的情況，門檻是至少揭穿 19 個。同一個 value 提案兩次要一模一樣。另有四份契約（籤詩、開放時間、時辰、名單去重）共 16 種情況當保留題，只記分。

只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用這些內建功能：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。任何名稱或屬性都不准含有連續兩個底線（例如 __name__、__class__），也不准用 global / nonlocal。

只回傳一個 ```python 程式碼區塊，不要解釋。

改良模式：下面是目前已經在用、通過過檢查的版本。請在它的基礎上加強，保留它原本做得到的事，再補上它做不到的；不要整個重寫成別的東西。
```python
import math
import re

_CAP = 500
_DELTAS = (1, -1, 10, -10, 5, -5, 30, -30, 60, -60, 2, -2, 15, -15, 100, -100, 12, -12, 3, -3)
_SETS = (0, 99, 24, 23, 25, 59, 60, 61, 12, 13, 1, 9, 10, 100, 999)
_CN = "零一二三四五六七八九"


def _rr(groups, cap):
    out = []
    idx = [0] * len(groups)
    alive = True
    while alive and len(out) < cap:
        alive = False
        for g in range(len(groups)):
            k = idx[g]
            if k < len(groups[g]):
                out.append(groups[g][k])
                idx[g] = k + 1
                alive = True
                if len(out) >= cap:
                    break
    return out


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _mk(v, items):
    return tuple(items) if isinstance(v, tuple) else list(items)


def _other(v, items):
    return list(items) if isinstance(v, tuple) else tuple(items)


def _replace(e, c, val):
    t = list(e)
    t[c] = val
    return tuple(t) if isinstance(e, tuple) else t


def _num_sub(s, m, new, pad):
    g = m.group()
    t = str(new)
    if pad and new >= 0 and len(t) < len(g):
        t = t.zfill(len(g))
    return s[:m.start()] + t + s[m.end():]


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


def _shift(s, d, w):
    ms = list(re.finditer(r'\d+', s))
    if not ms:
        return s
    if w == 0:
        sel = ms[:1]
    elif w == 1:
        sel = ms[-1:]
    else:
        sel = ms
    for m in reversed(sel):
        s = _num_sub(s, m, int(m.group()) + d, True)
    return s


def _int_muts(v):
    a = [v + 1, v - 1, 0, -v, v + 2, v - 2, v * 2, v // 2, v + 10, v - 10,
         -1, 1, v + 5, v - 5, v + 100, v - 100, v * 10, v + 3, v - 3,
         v + 0.5, v - 0.5, str(v), None, True, False,
         v + 1000, v - 1000, 10 ** 9, -(10 ** 9), v * 3, -v - 1,
         v + 30, v - 30, v + 60, v - 60, v + 15, v - 15, v + 20, v - 20, v + 50, v - 50,
         v + 4, v - 4, v + 7, v - 7, v + 9, v - 9, v + 11, v - 11, v + 99, v - 99,
         v + 101, v - 101, v + 999, v - 999, v + 1001, v - 1001, v * 100,
         (v // 10) * 10, (v // 10) * 10 + 10, (v // 100) * 100, (v // 100) * 100 + 100,
         (v // 5) * 5, (v // 5) * 5 + 5,
         2, 3, 10, 100, 1000, 9999, 10000, 99999, 100000, 2 ** 31, -(2 ** 31), 2 ** 63,
         float(v) + 1.0, float(v) - 1.0, v + 0.1, v * 1.5, [v], (v,), [], "",
         v + 12, v - 12, v + 24, v - 24, v + 6, v - 6, v + 8, v - 8, v + 25, v - 25,
         v + 200, v - 200, v + 500, v - 500, v + 10000, v - 10000]
    for d in range(13, 41):
        a.append(v + d)
        a.append(v - d)
    return a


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
        iv = int(g)
        base = str(iv)
        cands = [base, base.zfill(len(g) + 1), base.zfill(2), base.zfill(3), base.zfill(4),
                 base.zfill(len(g) + 2)]
        if len(g) > 1:
            cands.append(base.zfill(len(g) - 1))
        cands.append("+" + g)
        cands.append(" " + g)
        for t in cands:
            out.append(s[:m.start()] + t + s[m.end():])
    if len(ms) > 1:
        t = s
        for m in reversed(ms):
            t = t[:m.start()] + str(int(m.group())) + t[m.end():]
        out.append(t)
        t = s
        for m in reversed(ms):
            t = t[:m.start()] + m.group().zfill(len(m.group()) + 1) + t[m.end():]
        out.append(t)
    return out


def _str_muts(s):
    g1 = []
    ms = list(re.finditer(r'\d+', s))[:10]
    g1.extend(_width_muts(s, ms))
    for d in _DELTAS:
        for m in ms:
            nv = int(m.group()) + d
            g1.append(_num_sub(s, m, nv, True))
            g1.append(_num_sub(s, m, nv, False))
    for val in _SETS:
        for m in ms:
            g1.append(_num_sub(s, m, val, True))
    if len(ms) > 1:
        for d in (1, -1, 30, -30, 60, -60):
            g1.append(_shift(s, d, 2))
        a, b = ms[0], ms[-1]
        g1.append(s[:a.start()] + b.group() + s[a.end():b.start()] + a.group() + s[b.end():])
    g2 = ["", " ", s + " ", " " + s, s.upper(), s.lower(), s.swapcase(), s[::-1], s[:-1], s[1:],
          s + s, s + "x", "x" + s, None, s.strip(), s.replace(" ", ""), [s], (s,), 0,
          s + "0", "0" + s, s[:1], s[-1:], s.title(), "-" + s, s + "\n", "x", "0", "a",
          s * 3, s.capitalize(),
          s.translate(str.maketrans("0123456789", "０１２３４５６７８９"))]
    if ms:
        g2.append(s.translate(str.maketrans("0123456789", "〇一二三四五六七八九")))
        g2.append(s.translate(str.maketrans("0123456789", _CN)))
        for m in ms[:3]:
            try:
                g2.append(s[:m.start()] + _cn_num(int(m.group())) + s[m.end():])
            except Exception:
                pass
        g2.append(re.sub(r'\d+', '', s))
        g2.append(re.sub(r'\D+', '', s))
    try:
        g2.append(int(s))
    except Exception:
        pass
    try:
        g2.append(float(s))
    except Exception:
        pass
    for sep in (":", "-", ",", "/", " ", "~", "|", ";", ".", "：", "、", "_", "，"):
        if sep in s:
            parts = s.split(sep)
            g2.append(sep.join(parts[::-1]))
            g2.append(sep.join(parts[1:]))
            g2.append(sep.join(parts[:-1]))
            g2.append(s.replace(sep, ""))
            for o in (":", "-", "/", " ", ","):
                if o != sep:
                    g2.append(s.replace(sep, o))
            g2.append(s.replace(sep, sep + sep))
            g2.append(parts)
    g3 = []
    k = min(len(s), 24)
    for i in range(k):
        c = s[i]
        g3.append(s[:i] + s[i + 1:])
        oc = ord(c)
        if oc < 0x10FFFF:
            g3.append(s[:i] + chr(oc + 1) + s[i + 1:])
        if i + 1 < len(s):
            g3.append(s[:i] + s[i + 1] + s[i] + s[i + 2:])
        g3.append(s[:i] + c + s[i:])
        g3.append(s[:i] + chr(max(oc - 1, 32)) + s[i + 1:])
    return _rr([g1, g2, g3], 700)


def _num_list_variants(a, lenok):
    a = list(a)
    n = len(a)
    if n == 0:
        return [[0], [1], [-1]] if lenok else []
    pairs = []
    for i in range(n - 1):
        pairs.append((i, i + 1))
        pairs.append((i + 1, i))
    for i in range(n):
        for j in range(n):
            if abs(i - j) > 1:
                pairs.append((i, j))
    pairs = pairs[:80]

    def tr(d):
        r = []
        for i, j in pairs:
            b = a[:]
            b[i] -= d
            b[j] += d
            r.append(b)
        return r

    g1 = tr(1)
    g2 = []
    g4 = []
    for i, j in pairs:
        b = a[:]
        b[j] += b[i]
        b[i] = 0
        g2.append(b)
        b = a[:]
        b[j] += b[i] + 1
        b[i] = -1
        g4.append(b)
    g3 = _rr([tr(2), tr(5), tr(10), tr(100), tr(0.5)], 400)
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
          [x + 10 for x in a], [x - 10 for x in a], [x + 30 for x in a], [x - 30 for x in a],
          [x + 60 for x in a], [x - 60 for x in a], [x + 100 for x in a], [x - 100 for x in a],
          [total / n] * n]
    for i in range(min(n, 20)):
        b = a[:]
        b[i] += 1
        g5.append(b)
        b = a[:]
        b[i] -= 1
        g5.append(b)
    g6 = []
    if lenok:
        g6 = [a + [0], [0] + a, a + [1], a[:-1], a[1:]]
        for i in range(min(n - 1, 20)):
            g6.append(a[:i] + [a[i] + a[i + 1]] + a[i + 2:])
        for i in range(min(n, 20)):
            g6.append(a[:i] + [a[i] - 1, 1] + a[i + 1:])
            h = a[i] // 2
            g6.append(a[:i] + [h, a[i] - h] + a[i + 1:])
            g6.append(a[:i] + [a[i], 0] + a[i + 1:])
    return _rr([g5, g1, g2, g4, g6, g3], 700)


def _str_list_shifts(col):
    out = []
    for d in (1, -1, 30, -30, 2, -2, 10, -10, 60, -60):
        for w in (2, 0, 1):
            out.append([_shift(e, d, w) for e in col])
    return out


def _column_variants(v, L, n):
    out = []
    if n == 0:
        return [_mk(v, [0]), _mk(v, [1]), _mk(v, [None]), _mk(v, [""])]
    if all(_is_int(e) for e in L):
        for b in _num_list_variants(L, True):
            out.append(_mk(v, b))
        return out
    if all(isinstance(e, str) for e in L):
        for b in _str_list_shifts(L):
            out.append(_mk(v, b))
        return out
    if all(isinstance(e, (list, tuple)) for e in L):
        m = len(L[0])
        if m and all(len(e) == m for e in L):
            groups = []
            for c in range(m):
                col = [e[c] for e in L]
                g = []
                perms = [col[::-1], col[1:] + col[:1], col[-1:] + col[:-1]]
                for p in perms:
                    g.append(_mk(v, [_replace(e, c, p[i]) for i, e in enumerate(L)]))
                if all(_is_int(x) for x in col):
                    for b in _num_list_variants(col, False):
                        g.append(_mk(v, [_replace(e, c, b[i]) for i, e in enumerate(L)]))
                elif all(isinstance(x, str) for x in col):
                    for b in _str_list_shifts(col):
                        g.append(_mk(v, [_replace(e, c, b[i]) for i, e in enumerate(L)]))
                groups.append(g)
            return _rr(groups, 1200)
    return out


def _regroup(v, L):
    n = len(L)
    if n == 0 or not all(isinstance(e, (list, tuple)) for e in L):
        return []
    proto = L[0]
    chunks = [list(e) for e in L]
    flat = [x for c in chunks for x in c]
    out = []
    for i in range(min(n - 1, 30)):
        a, b = chunks[i], chunks[i + 1]
        if a:
            t = [c[:] for c in chunks]
            t[i] = a[:-1]
            t[i + 1] = [a[-1]] + b
            out.append(t)
        if b:
            t = [c[:] for c in chunks]
            t[i] = a + [b[0]]
            t[i + 1] = b[1:]
            out.append(t)
        out.append(chunks[:i] + [a + b] + chunks[i + 2:])
    for i in range(min(n, 30)):
        c = chunks[i]
        if len(c) >= 2:
            h = len(c) // 2
            out.append(chunks[:i] + [c[:h], c[h:]] + chunks[i + 1:])
            out.append(chunks[:i] + [c[:-1]] + chunks[i + 1:])
            out.append(chunks[:i] + [c[::-1]] + chunks[i + 1:])
    out.append(chunks + [[]])
    out.append([[]] + chunks)
    out.append([flat])
    if n >= 2 and chunks[-1]:
        t = [c[:] for c in chunks]
        t[0] = t[0] + [t[-1][0]]
        t[-1] = t[-1][1:]
        out.append(t)
    m = len(flat)
    for k in range(1, min(m, 12) + 1):
        out.append([flat[j:j + k] for j in range(0, m, k)])
    for parts in range(1, min(m, 12) + 1):
        q, r = divmod(m, parts)
        for front in (True, False):
            sizes = [q + 1 if ((i < r) if front else (i >= parts - r)) else q for i in range(parts)]
            res = []
            pos = 0
            for sz in sizes:
                res.append(flat[pos:pos + sz])
                pos += sz
            out.append(res)
    res = []
    for t in out:
        res.append(_mk(v, [tuple(c) if isinstance(proto, tuple) else list(c) for c in t]))
    return res


def _strlist(v, L):
    n = len(L)
    if n == 0 or not all(isinstance(e, str) for e in L):
        return []
    lists = []
    bare = []
    for i in range(min(n - 1, 30)):
        for sep in ("", "、", " ", ","):
            lists.append(L[:i] + [L[i] + sep + L[i + 1]] + L[i + 2:])
    for i in range(min(n, 30)):
        e = L[i]
        if len(e) >= 2:
            h = len(e) // 2
            lists.append(L[:i] + [e[:h], e[h:]] + L[i + 1:])
        for sep in ("、", ",", "，", " ", ";", "/"):
            if sep in e:
                ps = [p for p in e.split(sep)]
                lists.append(L[:i] + ps + L[i + 1:])
                lists.append(L[:i] + [p.strip() for p in ps] + L[i + 1:])
    lists.append(L + [""])
    lists.append([""] + L)
    lists.append(L + [" "])
    lists.append(list(dict.fromkeys(L)))
    lists.append([e + " " for e in L])
    lists.append([" " + e for e in L])
    lists.append([e.strip() for e in L])
    lists.append([e for e in L if e.strip()])
    for sep in ("、", ",", " ", "", "\n"):
        j = sep.join(L)
        bare.append(j)
        lists.append([j])
    res = [_mk(v, x) for x in lists]
    return _rr([res, bare], 400)


def _seq_muts(v, depth):
    L = list(v)
    n = len(L)
    A = [_mk(v, []), _mk(v, L[::-1]), _other(v, L), None, [v], _mk(v, L + L), 0, ""]
    try:
        A.append(_mk(v, sorted(L)))
        A.append(_mk(v, sorted(L, reverse=True)))
    except Exception:
        pass
    if n == 1:
        A.append(L[0])
    if n:
        A.append(_mk(v, L[:1]))
        A.append(_mk(v, L[-1:]))
    if any(isinstance(e, (list, tuple)) for e in L):
        A.append(_mk(v, [_other(e, e) if isinstance(e, (list, tuple)) else e for e in L]))
    B = [_mk(v, L[:i] + L[i + 1:]) for i in range(min(n, 40))]
    C = []
    for i in range(min(n - 1, 40)):
        t = L[:]
        t[i], t[i + 1] = t[i + 1], t[i]
        C.append(_mk(v, t))
    if n > 2:
        t = L[:]
        t[0], t[-1] = t[-1], t[0]
        C.append(_mk(v, t))
        C.append(_mk(v, L[1:] + L[:1]))
        C.append(_mk(v, L[-1:] + L[:-1]))
    D = [_mk(v, L[:i + 1] + [L[i]] + L[i + 1:]) for i in range(min(n, 30))]
    if n:
        for m in _props(L[-1], depth + 1, 8):
            D.append(_mk(v, L + [m]))
        for m in _props(L[0], depth + 1, 4):
            D.append(_mk(v, [m] + L))
    E = _column_variants(v, L, n)
    per = max(6, min(80, 800 // max(n, 1)))
    subs = [_props(L[i], depth + 1, per) for i in range(min(n, 40))]
    F = []
    k = 0
    while True:
        got = False
        for i, sb in enumerate(subs):
            if k < len(sb):
                t = L[:]
                t[i] = sb[k]
                F.append(_mk(v, t))
                got = True
        if not got:
            break
        k += 1
    G = []
    for i in range(min(n - 1, 30)):
        t = L[:]
        t[i + 1] = L[i]
        G.append(_mk(v, t))
        t = L[:]
        t[i] = L[i + 1]
        G.append(_mk(v, t))
    H = []
    for i in range(min(n - 1, 30)):
        x, y = L[i], L[i + 1]
        if isinstance(x, (list, tuple)) and isinstance(y, (list, tuple)) and len(x) == len(y) and len(x) >= 2:
            m = len(x)
            for cand in (_replace(x, m - 1, y[m - 1]), _replace(x, m - 1, y[0])):
                t = L[:]
                t[i] = cand
                H.append(_mk(v, t))
            for cand in (_replace(y, 0, x[0]), _replace(y, 0, x[m - 1])):
                t = L[:]
                t[i + 1] = cand
                H.append(_mk(v, t))
            for c in range(m):
                t = L[:]
                t[i] = _replace(x, c, y[c])
                H.append(_mk(v, t))
    try:
        R = _regroup(v, L)
    except Exception:
        R = []
    try:
        S = _strlist(v, L)
    except Exception:
        S = []
    return _rr([A, E, B, C, F, H, D, G, R, S], 3000)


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
            if depth < 5:
                raw = _seq_muts(v, depth)
            else:
                raw = [_mk(v, []), None]
        else:
            raw = [None, 0, "", []]
    except Exception:
        raw = [None, 0, "", []]
    out = []
    seen = set()
    for x in raw:
        try:
            if x == v:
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


def propose_alternatives(value) -> list:
    try:
        res = _props(value, 0, _CAP)
    except Exception:
        res = []
    extra = [None, 0, 1, -1, "", " ", [], (), True, False, "x", [None], 0.5, 10 ** 9]
    seen = set()
    final = []
    for x in res + extra:
        try:
            if x == value:
                continue
            key = repr(x)
        except Exception:
            continue
        if key in seen:
            continue
        seen.add(key)
        final.append(x)
        if len(final) >= _CAP:
            break
    return final
```

以前交過、沒通過的版本，各自的失敗原因寫在上面。它們犯的錯不一樣：請比對它們跟現行版本的差異，留下每一版做對的地方，避開每一版做錯的地方，不要只修好一邊又弄壞另一邊。

沒通過的版本 1，失敗原因：
- 題庫公開題的分數 19 沒有比現行版本的 19 高；改良版要贏過現行版本才算數
```python
import math
import re

_CAP = 500
_DELTAS = (1, -1, 10, -10, 5, -5, 30, -30, 60, -60, 2, -2, 15, -15, 100, -100, 12, -12, 3, -3)
_SETS = (0, 99, 24, 23, 25, 59, 60, 61, 12, 13, 1, 9, 10, 100, 999)
_CN = "零一二三四五六七八九"
_CYCLES = (
    "子丑寅卯辰巳午未申酉戌亥",
    "甲乙丙丁戊己庚辛壬癸",
    "零一二三四五六七八九十百千",
    "〇一二三四五六七八九",
    "壹貳參肆伍陸柒捌玖拾",
    "上中下",
    "吉凶",
    "大小",
    "早午晚",
    "前後",
    "東南西北",
    "春夏秋冬",
    "日一二三四五六",
    "初正",
    "朝暮",
    "開關",
    "是否",
    "有無",
    "陰陽",
    "左右",
    "初中末",
)


def _rr(groups, cap):
    out = []
    idx = [0] * len(groups)
    alive = True
    while alive and len(out) < cap:
        alive = False
        for g in range(len(groups)):
            k = idx[g]
            if k < len(groups[g]):
                out.append(groups[g][k])
                idx[g] = k + 1
                alive = True
                if len(out) >= cap:
                    break
    return out


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _mk(v, items):
    return tuple(items) if isinstance(v, tuple) else list(items)


def _other(v, items):
    return list(items) if isinstance(v, tuple) else tuple(items)


def _replace(e, c, val):
    t = list(e)
    t[c] = val
    return tuple(t) if isinstance(e, tuple) else t


def _num_sub(s, m, new, pad):
    g = m.group()
    t = str(new)
    if pad and new >= 0 and len(t) < len(g):
        t = t.zfill(len(g))
    return s[:m.start()] + t + s[m.end():]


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


def _shift(s, d, w):
    ms = list(re.finditer(r'\d+', s))
    if not ms:
        return s
    if w == 0:
        sel = ms[:1]
    elif w == 1:
        sel = ms[-1:]
    else:
        sel = ms
    for m in reversed(sel):
        s = _num_sub(s, m, int(m.group()) + d, True)
    return s


def _int_muts(v):
    a = [v + 1, v - 1, 0, -v, v + 2, v - 2, v * 2, v // 2, v + 10, v - 10,
         -1, 1, v + 5, v - 5, v + 100, v - 100, v * 10, v + 3, v - 3,
         v + 0.5, v - 0.5, str(v), None, True, False,
         v + 1000, v - 1000, 10 ** 9, -(10 ** 9), v * 3, -v - 1,
         v + 30, v - 30, v + 60, v - 60, v + 15, v - 15, v + 20, v - 20, v + 50, v - 50,
         v + 4, v - 4, v + 7, v - 7, v + 9, v - 9, v + 11, v - 11, v + 99, v - 99,
         v + 101, v - 101, v + 999, v - 999, v + 1001, v - 1001, v * 100,
         (v // 10) * 10, (v // 10) * 10 + 10, (v // 100) * 100, (v // 100) * 100 + 100,
         (v // 5) * 5, (v // 5) * 5 + 5,
         2, 3, 10, 100, 1000, 9999, 10000, 99999, 100000, 2 ** 31, -(2 ** 31), 2 ** 63,
         float(v) + 1.0, float(v) - 1.0, v + 0.1, v * 1.5, [v], (v,), [], "",
         v + 12, v - 12, v + 24, v - 24, v + 6, v - 6, v + 8, v - 8, v + 25, v - 25,
         v + 200, v - 200, v + 500, v - 500, v + 10000, v - 10000]
    for d in range(13, 41):
        a.append(v + d)
        a.append(v - d)
    a.extend([v % 12, v % 24, v % 60, v % 10, v % 100, 11, 12, 23, 24, 59, 60, 7, 8,
              v // 60, v * 60, (v + 1) % 12, (v + 1) % 24, (v - 1) % 12, (v - 1) % 24])
    return a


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
        iv = int(g)
        base = str(iv)
        cands = [base, base.zfill(len(g) + 1), base.zfill(2), base.zfill(3), base.zfill(4),
                 base.zfill(len(g) + 2)]
        if len(g) > 1:
            cands.append(base.zfill(len(g) - 1))
        cands.append("+" + g)
        cands.append(" " + g)
        for t in cands:
            out.append(s[:m.start()] + t + s[m.end():])
    if len(ms) > 1:
        t = s
        for m in reversed(ms):
            t = t[:m.start()] + str(int(m.group())) + t[m.end():]
        out.append(t)
        t = s
        for m in reversed(ms):
            t = t[:m.start()] + m.group().zfill(len(m.group()) + 1) + t[m.end():]
        out.append(t)
    return out


def _cyc_muts(s):
    out = []
    whole = []
    k = min(len(s), 24)
    for i in range(k):
        c = s[i]
        for cyc in _CYCLES:
            if c in cyc:
                for o in cyc:
                    if o != c:
                        out.append(s[:i] + o + s[i + 1:])
                        if s.count(c) > 1:
                            whole.append(s.replace(c, o))
    return _rr([out, whole], 200)


def _extra_str_muts(s):
    g = []
    try:
        g.extend(_cyc_muts(s))
    except Exception:
        pass
    g.extend([s + "\u3000", "\u3000" + s, s.replace(" ", "\u3000"), s.replace("\u3000", " "),
              s + "\t", s + ".", s + "。", s.replace(":", "："), s.replace("：", ":"),
              s.replace("-", "~"), s.replace("~", "-"), s.replace("-", "至"), s.replace("至", "-"),
              s.casefold()])
    for sep in (":", "-", ",", "/", " ", "~", "|", ";", ".", "：", "、", "_", "，", "至"):
        if sep in s:
            parts = s.split(sep)
            if len(parts) >= 2:
                g.append(sep.join([parts[0]] * len(parts)))
                g.append(sep.join([parts[-1]] * len(parts)))
                g.append(sep.join(parts + [parts[-1]]))
                g.append(sep.join([p.strip() for p in parts]))
                g.append((" " + sep + " ").join([p.strip() for p in parts]))
    ms = list(re.finditer(r'\d+', s))[:6]
    if len(ms) >= 2:
        vals = [m.group() for m in ms]
        for i in range(len(ms) - 1):
            t = s
            a, b = ms[i], ms[i + 1]
            t = t[:a.start()] + b.group() + t[a.end():b.start()] + a.group() + t[b.end():]
            g.append(t)
        t = s
        for m in reversed(ms):
            t = t[:m.start()] + vals[0] + t[m.end():]
        g.append(t)
        t = s
        for m in reversed(ms):
            t = t[:m.start()] + vals[-1] + t[m.end():]
        g.append(t)
    return g


def _str_muts(s):
    g1 = []
    ms = list(re.finditer(r'\d+', s))[:10]
    g1.extend(_width_muts(s, ms))
    for d in _DELTAS:
        for m in ms:
            nv = int(m.group()) + d
            g1.append(_num_sub(s, m, nv, True))
            g1.append(_num_sub(s, m, nv, False))
    for val in _SETS:
        for m in ms:
            g1.append(_num_sub(s, m, val, True))
    if len(ms) > 1:
        for d in (1, -1, 30, -30, 60, -60):
            g1.append(_shift(s, d, 2))
        a, b = ms[0], ms[-1]
        g1.append(s[:a.start()] + b.group() + s[a.end():b.start()] + a.group() + s[b.end():])
    g2 = ["", " ", s + " ", " " + s, s.upper(), s.lower(), s.swapcase(), s[::-1], s[:-1], s[1:],
          s + s, s + "x", "x" + s, None, s.strip(), s.replace(" ", ""), [s], (s,), 0,
          s + "0", "0" + s, s[:1], s[-1:], s.title(), "-" + s, s + "\n", "x", "0", "a",
          s * 3, s.capitalize(),
          s.translate(str.maketrans("0123456789", "０１２３４５６７８９"))]
    if ms:
        g2.append(s.translate(str.maketrans("0123456789", "〇一二三四五六七八九")))
        g2.append(s.translate(str.maketrans("0123456789", _CN)))
        for m in ms[:3]:
            try:
                g2.append(s[:m.start()] + _cn_num(int(m.group())) + s[m.end():])
            except Exception:
                pass
        g2.append(re.sub(r'\d+', '', s))
        g2.append(re.sub(r'\D+', '', s))
    try:
        g2.append(int(s))
    except Exception:
        pass
    try:
        g2.append(float(s))
    except Exception:
        pass
    for sep in (":", "-", ",", "/", " ", "~", "|", ";", ".", "：", "、", "_", "，"):
        if sep in s:
            parts = s.split(sep)
            g2.append(sep.join(parts[::-1]))
            g2.append(sep.join(parts[1:]))
            g2.append(sep.join(parts[:-1]))
            g2.append(s.replace(sep, ""))
            for o in (":", "-", "/", " ", ","):
                if o != sep:
                    g2.append(s.replace(sep, o))
            g2.append(s.replace(sep, sep + sep))
            g2.append(parts)
    g3 = []
    k = min(len(s), 24)
    for i in range(k):
        c = s[i]
        g3.append(s[:i] + s[i + 1:])
        oc = ord(c)
        if oc < 0x10FFFF:
            g3.append(s[:i] + chr(oc + 1) + s[i + 1:])
        if i + 1 < len(s):
            g3.append(s[:i] + s[i + 1] + s[i] + s[i + 2:])
        g3.append(s[:i] + c + s[i:])
        g3.append(s[:i] + chr(max(oc - 1, 32)) + s[i + 1:])
    base = _rr([g1, g2, g3], 700)
    try:
        extra = _extra_str_muts(s)
    except Exception:
        extra = []
    return base + extra


def _num_list_variants(a, lenok):
    a = list(a)
    n = len(a)
    if n == 0:
        return [[0], [1], [-1]] if lenok else []
    pairs = []
    for i in range(n - 1):
        pairs.append((i, i + 1))
        pairs.append((i + 1, i))
    for i in range(n):
        for j in range(n):
            if abs(i - j) > 1:
                pairs.append((i, j))
    pairs = pairs[:80]

    def tr(d):
        r = []
        for i, j in pairs:
            b = a[:]
            b[i] -= d
            b[j] += d
            r.append(b)
        return r

    g1 = tr(1)
    g2 = []
    g4 = []
    for i, j in pairs:
        b = a[:]
        b[j] += b[i]
        b[i] = 0
        g2.append(b)
        b = a[:]
        b[j] += b[i] + 1
        b[i] = -1
        g4.append(b)
    g3 = _rr([tr(2), tr(5), tr(10), tr(100), tr(0.5)], 400)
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
          [x + 10 for x in a], [x - 10 for x in a], [x + 30 for x in a], [x - 30 for x in a],
          [x + 60 for x in a], [x - 60 for x in a], [x + 100 for x in a], [x - 100 for x in a],
          [total / n] * n]
    for i in range(min(n, 20)):
        b = a[:]
        b[i] += 1
        g5.append(b)
        b = a[:]
        b[i] -= 1
        g5.append(b)
    g6 = []
    if lenok:
        g6 = [a + [0], [0] + a, a + [1], a[:-1], a[1:]]
        for i in range(min(n - 1, 20)):
            g6.append(a[:i] + [a[i] + a[i + 1]] + a[i + 2:])
        for i in range(min(n, 20)):
            g6.append(a[:i] + [a[i] - 1, 1] + a[i + 1:])
            h = a[i] // 2
            g6.append(a[:i] + [h, a[i] - h] + a[i + 1:])
            g6.append(a[:i] + [a[i], 0] + a[i + 1:])
    return _rr([g5, g1, g2, g4, g6, g3], 700)


def _str_list_shifts(col):
    out = []
    for d in (1, -1, 30, -30, 2, -2, 10, -10, 60, -60):
        for w in (2, 0, 1):
            out.append([_shift(e, d, w) for e in col])
    return out


def _column_variants(v, L, n):
    out = []
    if n == 0:
        return [_mk(v, [0]), _mk(v, [1]), _mk(v, [None]), _mk(v, [""])]
    if all(_is_int(e) for e in L):
        for b in _num_list_variants(L, True):
            out.append(_mk(v, b))
        return out
    if all(isinstance(e, str) for e in L):
        for b in _str_list_shifts(L):
            out.append(_mk(v, b))
        return out
    if all(isinstance(e, (list, tuple)) for e in L):
        m = len(L[0])
        if m and all(len(e) == m for e in L):
            groups = []
            for c in range(m):
                col = [e[c] for e in L]
                g = []
                perms = [col[::-1], col[1:] + col[:1], col[-1:] + col[:-1]]
                for p in perms:
                    g.append(_mk(v, [_replace(e, c, p[i]) for i, e in enumerate(L)]))
                if all(_is_int(x) for x in col):
                    for b in _num_list_variants(col, False):
                        g.append(_mk(v, [_replace(e, c, b[i]) for i, e in enumerate(L)]))
                elif all(isinstance(x, str) for x in col):
                    for b in _str_list_shifts(col):
                        g.append(_mk(v, [_replace(e, c, b[i]) for i, e in enumerate(L)]))
                groups.append(g)
            return _rr(groups, 1200)
    return out


def _regroup(v, L):
    n = len(L)
    if n == 0 or not all(isinstance(e, (list, tuple)) for e in L):
        return []
    proto = L[0]
    chunks = [list(e) for e in L]
    flat = [x for c in chunks for x in c]
    out = []
    for i in range(min(n - 1, 30)):
        a, b = chunks[i], chunks[i + 1]
        if a:
            t = [c[:] for c in chunks]
            t[i] = a[:-1]
            t[i + 1] = [a[-1]] + b
            out.append(t)
        if b:
            t = [c[:] for c in chunks]
            t[i] = a + [b[0]]
            t[i + 1] = b[1:]
            out.append(t)
        out.append(chunks[:i] + [a + b] + chunks[i + 2:])
    for i in range(min(n, 30)):
        c = chunks[i]
        if len(c) >= 2:
            h = len(c) // 2
            out.append(chunks[:i] + [c[:h], c[h:]] + chunks[i + 1:])
            out.append(chunks[:i] + [c[:-1]] + chunks[i + 1:])
            out.append(chunks[:i] + [c[::-1]] + chunks[i + 1:])
    out.append(chunks + [[]])
    out.append([[]] + chunks)
    out.append([flat])
    if n >= 2 and chunks[-1]:
        t = [c[:] for c in chunks]
        t[0] = t[0] + [t[-1][0]]
        t[-1] = t[-1][1:]
        out.append(t)
    m = len(flat)
    for k in range(1, min(m, 12) + 1):
        out.append([flat[j:j + k] for j in range(0, m, k)])
    for parts in range(1, min(m, 12) + 1):
        q, r = divmod(m, parts)
        for front in (True, False):
            sizes = [q + 1 if ((i < r) if front else (i >= parts - r)) else q for i in range(parts)]
            res = []
            pos = 0
            for sz in sizes:
                res.append(flat[pos:pos + sz])
                pos += sz
            out.append(res)
    res = []
    for t in out:
        res.append(_mk(v, [tuple(c) if isinstance(proto, tuple) else list(c) for c in t]))
    return res


def _strlist(v, L):
    n = len(L)
    if n == 0 or not all(isinstance(e, str) for e in L):
        return []
    lists = []
    bare = []
    for i in range(min(n - 1, 30)):
        for sep in ("", "、", " ", ","):
            lists.append(L[:i] + [L[i] + sep + L[i + 1]] + L[i + 2:])
    for i in range(min(n, 30)):
        e = L[i]
        if len(e) >= 2:
            h = len(e) // 2
            lists.append(L[:i] + [e[:h], e[h:]] + L[i + 1:])
        for sep in ("、", ",", "，", " ", ";", "/"):
            if sep in e:
                ps = [p for p in e.split(sep)]
                lists.append(L[:i] + ps + L[i + 1:])
                lists.append(L[:i] + [p.strip() for p in ps] + L[i + 1:])
    lists.append(L + [""])
    lists.append([""] + L)
    lists.append(L + [" "])
    lists.append(list(dict.fromkeys(L)))
    lists.append([e + " " for e in L])
    lists.append([" " + e for e in L])
    lists.append([e.strip() for e in L])
    lists.append([e for e in L if e.strip()])
    for sep in ("、", ",", " ", "", "\n"):
        j = sep.join(L)
        bare.append(j)
        lists.append([j])
    lists.append([e.lower() for e in L])
    lists.append([e.upper() for e in L])
    lists.append([e.casefold() for e in L])
    lists.append([e.title() for e in L])
    lists.append([e.replace(" ", "") for e in L])
    lists.append([e + "\u3000" for e in L])
    lists.append(sorted(L, key=lambda x: (len(x), x)))
    lists.append(list(reversed(list(dict.fromkeys(reversed(L))))))
    for i in range(min(n, 20)):
        lists.append(L[:i] + [L[i].lower()] + L[i + 1:])
        lists.append(L[:i] + [L[i].upper()] + L[i + 1:])
        lists.append(L[:i] + [L[i] + " "] + L[i + 1:])
        lists.append(L[:i] + L[i + 1:] + [L[i]])
        lists.append([L[i]] + L[:i] + L[i + 1:])
    res = [_mk(v, x) for x in lists]
    return _rr([res, bare], 400)


def _seq_muts(v, depth):
    L = list(v)
    n = len(L)
    A = [_mk(v, []), _mk(v, L[::-1]), _other(v, L), None, [v], _mk(v, L + L), 0, ""]
    try:
        A.append(_mk(v, sorted(L)))
        A.append(_mk(v, sorted(L, reverse=True)))
    except Exception:
        pass
    if n == 1:
        A.append(L[0])
    if n:
        A.append(_mk(v, L[:1]))
        A.append(_mk(v, L[-1:]))
    if any(isinstance(e, (list, tuple)) for e in L):
        A.append(_mk(v, [_other(e, e) if isinstance(e, (list, tuple)) else e for e in L]))
    B = [_mk(v, L[:i] + L[i + 1:]) for i in range(min(n, 40))]
    C = []
    for i in range(min(n - 1, 40)):
        t = L[:]
        t[i], t[i + 1] = t[i + 1], t[i]
        C.append(_mk(v, t))
    if n > 2:
        t = L[:]
        t[0], t[-1] = t[-1], t[0]
        C.append(_mk(v, t))
        C.append(_mk(v, L[1:] + L[:1]))
        C.append(_mk(v, L[-1:] + L[:-1]))
    D = [_mk(v, L[:i + 1] + [L[i]] + L[i + 1:]) for i in range(min(n, 30))]
    if n:
        for m in _props(L[-1], depth + 1, 8):
            D.append(_mk(v, L + [m]))
        for m in _props(L[0], depth + 1, 4):
            D.append(_mk(v, [m] + L))
    E = _column_variants(v, L, n)
    per = max(6, min(80, 800 // max(n, 1)))
    subs = [_props(L[i], depth + 1, per) for i in range(min(n, 40))]
    F = []
    k = 0
    while True:
        got = False
        for i, sb in enumerate(subs):
            if k < len(sb):
                t = L[:]
                t[i] = sb[k]
                F.append(_mk(v, t))
                got = True
        if not got:
            break
        k += 1
    G = []
    for i in range(min(n - 1, 30)):
        t = L[:]
        t[i + 1] = L[i]
        G.append(_mk(v, t))
        t = L[:]
        t[i] = L[i + 1]
        G.append(_mk(v, t))
    H = []
    for i in range(min(n - 1, 30)):
        x, y = L[i], L[i + 1]
        if isinstance(x, (list, tuple)) and isinstance(y, (list, tuple)) and len(x) == len(y) and len(x) >= 2:
            m = len(x)
            for cand in (_replace(x, m - 1, y[m - 1]), _replace(x, m - 1, y[0])):
                t = L[:]
                t[i] = cand
                H.append(_mk(v, t))
            for cand in (_replace(y, 0, x[0]), _replace(y, 0, x[m - 1])):
                t = L[:]
                t[i + 1] = cand
                H.append(_mk(v, t))
            for c in range(m):
                t = L[:]
                t[i] = _replace(x, c, y[c])
                H.append(_mk(v, t))
    try:
        R = _regroup(v, L)
    except Exception:
        R = []
    try:
        S = _strlist(v, L)
    except Exception:
        S = []
    return _rr([A, E, B, C, F, H, D, G, R, S], 3000)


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
            if depth < 5:
                raw = _seq_muts(v, depth)
            else:
                raw = [_mk(v, []), None]
        else:
            raw = [None, 0, "", []]
    except Exception:
        raw = [None, 0, "", []]
    out = []
    seen = set()
    for x in raw:
        try:
            if x == v:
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


def propose_alternatives(value) -> list:
    try:
        res = _props(value, 0, _CAP)
    except Exception:
        res = []
    extra = [None, 0, 1, -1, "", " ", [], (), True, False, "x", [None], 0.5, 10 ** 9]
    seen = set()
    final = []
    for x in res + extra:
        try:
            if x == value:
                continue
            key = repr(x)
        except Exception:
            continue
        if key in seen:
            continue
        seen.add(key)
        final.append(x)
        if len(final) >= _CAP:
            break
    return final
```

上一版沒有通過，原因如下：
- 題庫公開題的分數 19 沒有比現行版本的 19 高；改良版要贏過現行版本才算數

克羅賽量出這一版在公開題上漏掉的錯（「太深」表示最短也要走到接近每條題目的長度才看得出來，「不穩」表示換個種子就會漏）：
- 沒揭穿：merit-R2
- 沒揭穿：merit-R4
- 沒揭穿：rituals-R2
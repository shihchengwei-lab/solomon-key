你是工匠馬巴斯。請用 Python 寫出下面這個函式的實作。

函式簽名：def propose_alternatives(value) -> list
用途：凱姆的提案器：value 是某份契約範例裡的「正確答案」（可能是整數、布林、字串、None、或由它們組成的 list / tuple，可以巢狀）。回傳一批『看起來像、但不一樣』的別的答案。凱姆會拿這些答案去試契約的規則：如果某個別的答案也能通過全部規則，就代表契約少寫了規則。所以提案要盡量涵蓋各種『規則可能沒想到』的變化。
必須遵守的規則：
  R1. 回傳一個 list
  R2. 最多 20 個提案
  R3. 每個提案都和原本的 value 不同（用 == 比較）
範例（輸入 → 正確輸出）：
另外還有一個固定題庫評分（你看不到題目）：
  從香火值、功德分配、法會時段、籤號格式化、拆疏文名單五份契約，每次拿掉一條規則，用你的提案去試範例：只要某個提案和範例答案不同、卻能通過剩下的規則，就算揭穿漏洞。拿掉後根本不會有漏洞的情況不計分，五份契約共 19 種情況，每個範例答案最多只能提 20 個別的答案，門檻是至少揭穿 18 個。另有五份契約的 15 種情況當保留題，只記分。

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
- 題庫：只揭穿 17 個漏洞，門檻是 18 個
```python
import math
import re

_CAP = 500
_LIMIT = 20
_DELTAS = (1, -1, 10, -10, 5, -5, 30, -30, 60, -60, 2, -2, 15, -15, 100, -100, 12, -12, 3, -3)
_SETS = (0, 99, 24, 23, 25, 59, 60, 61, 12, 13, 1, 9, 10, 100, 999)
_CN = "零一二三四五六七八九"
_SEPS = ("、", ",", "，", " ", ";", "/")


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


# ---------- prioritized proposals (best ones first, so the first 20 count) ----------

def _uniq(base, items, cap):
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


def _tr(a, i, j, d):
    b = a[:]
    b[i] -= d
    b[j] += d
    return b


def _cur_int(v):
    return [v + 1, v - 1, -v if v else -1, 0, v + 10, v - 10, v * 10 if v else 10, v + 0.5,
            10 ** 9, -1, v * 2, v + 100, v - 100, v // 2, v + 5, v - 5, -(10 ** 9), 1,
            v + 1000, -10, v + 2, v - 2, v + 30, v + 60]


def _cur_str(s):
    ms = list(re.finditer(r'\d+', s))[:8]
    c = []
    if ms:
        m0, ml = ms[0], ms[-1]
        g0 = m0.group()
        i0 = int(g0)
        c.append(_num_sub(s, m0, i0 + 1, True))
        if len(ms) > 1:
            c.append(_num_sub(s, ml, int(ml.group()) + 1, True))
            c.append(_shift(s, 1, 2))
        b0 = str(i0)
        if b0 != g0:
            c.append(s[:m0.start()] + b0 + s[m0.end():])
        c.append(s[:m0.start()] + g0.zfill(len(g0) + 1) + s[m0.end():])
        if len(ms) >= 4 and len(ms) % 2 == 0:
            mh = ms[len(ms) // 2]
            t = _num_sub(s, mh, int(mh.group()) + 1, True)
            c.append(t)
            if len(t) == len(s):
                c.append(_num_sub(t, m0, i0 + 1, True))
        c.append(_num_sub(s, m0, i0 - 1, True))
        if len(ms) > 1:
            c.append(_num_sub(s, ml, int(ml.group()) - 1, True))
            t = s
            for m in reversed(ms):
                t = t[:m.start()] + str(int(m.group())) + t[m.end():]
            c.append(t)
        c.append(s[1:])
        c.append(s[:-1])
        c.append(s + " ")
        try:
            c.append(s[:m0.start()] + _cn_num(i0) + s[m0.end():])
        except Exception:
            pass
        c.append(s.translate(str.maketrans("0123456789", "０１２３４５６７８９")))
        if len(ms) > 1:
            c.append(s[:m0.start()] + ml.group() + s[m0.end():ml.start()] + g0 + s[ml.end():])
        c.append(_num_sub(s, m0, 0, True))
        c.append(_num_sub(s, m0, i0 + 10, True))
        c.append(_num_sub(s, m0, i0 + 100, True))
        c.append("")
        c.append(" " + s)
        c.append(re.sub(r'\D+', '', s))
        c.append(s.upper())
        c.append(s.lower())
        c.append(_shift(s, -1, 2))
    else:
        c = [s + " ", s[:-1], "", s[1:], s + s, " " + s, s + "x"]
        if len(s) >= 2:
            c.append(s[1] + s[0] + s[2:])
        c += [s.upper(), s.lower(), s[::-1], s + "\n", None, "x", s.strip(),
              s.replace(" ", ""), "　" + s]
    return c


def _cur_ints(v, L):
    a = L[:]
    n = len(a)
    c = []
    if n >= 2:
        c.append(_mk(v, _tr(a, 0, 1, 1)))
    c.append(_mk(v, a + [0]))
    b = a[:]
    b[0] += 1
    c.append(_mk(v, b))
    if n >= 2:
        b = a[:]
        b[1] += b[0] + 1
        b[0] = -1
        c.append(_mk(v, b))
        c.append(_mk(v, _tr(a, n - 1, 0, 1)))
    else:
        c.append(_mk(v, [-a[0] if a[0] else -1]))
    c.append(_mk(v, a[::-1]))
    if n >= 2:
        c.append(_mk(v, _tr(a, 0, 1, 0.5)))
    else:
        c.append(_mk(v, [a[0] + 0.5]))
    c.append(_mk(v, [x + 1 for x in a]))
    c.append(_other(v, a))
    total = sum(a)
    q, r = divmod(total, n)
    c.append(_mk(v, [q + 1 if i >= n - r else q for i in range(n)]))
    c.append(_mk(v, [q + 1 if i < r else q for i in range(n)]))
    c.append(_mk(v, [total] + [0] * (n - 1)))
    b = a[:]
    b[-1] += 1
    c.append(_mk(v, b))
    c.append(_mk(v, a[:-1] + [a[-1] - 1, 1]))
    if n >= 2:
        c.append(_mk(v, [a[0] + a[1]] + a[2:]))
    if n >= 3:
        c.append(_mk(v, _tr(a, 1, 2, 1)))
    c.append(_mk(v, sorted(a)))
    c.append(_mk(v, sorted(a, reverse=True)))
    if n >= 2:
        c.append(_mk(v, _tr(a, 0, 1, 10)))
    c.append(_mk(v, a[:-1]))
    b = a[:]
    b[0] -= 1
    c.append(_mk(v, b))
    c.append(_mk(v, []))
    c.append(_mk(v, [0] + a))
    if n >= 2:
        c.append(_mk(v, _tr(a, 1, 0, 1)))
        c.append(_mk(v, _tr(a, 0, n - 1, 1)))
    c.append(_mk(v, [x * 2 for x in a]))
    c.append(_mk(v, [x - 1 for x in a]))
    return c


def _cur_strs(v, L):
    n = len(L)
    c = []
    if n >= 2:
        for i in range(n - 1):
            if L[i] != L[i + 1]:
                t = L[:]
                t[i], t[i + 1] = t[i + 1], t[i]
                c.append(_mk(v, t))
                break
    c.append(_mk(v, L[:-1]))
    s0 = _uniq(L[0], _cur_str(L[0]), 8)
    sl = _uniq(L[-1], _cur_str(L[-1]), 8)
    if s0:
        c.append(_mk(v, [s0[0]] + L[1:]))
    c.append(_mk(v, L + [L[-1]]))
    sep = "、"
    for sp in _SEPS:
        if any(sp in e for e in L):
            sep = sp
            break
    if n >= 2:
        c.append(_mk(v, [L[0] + sep + L[1]] + L[2:]))
    c.append(_mk(v, L + [""]))
    done = False
    for i in range(n):
        for sp in _SEPS:
            if sp in L[i]:
                c.append(_mk(v, L[:i] + L[i].split(sp) + L[i + 1:]))
                done = True
                break
        if done:
            break
    if any(re.search(r'\d', e) for e in L):
        c.append(_mk(v, [_shift(e, 1, 2) for e in L]))
    if sl and n >= 2:
        c.append(_mk(v, L[:-1] + [sl[0]]))
    c.append(_mk(v, L[::-1]))
    c.append(_other(v, L))
    if n >= 2:
        c.append(_mk(v, [sep.join(L)]))
    c.append(_mk(v, L[1:]))
    for k in range(1, 5):
        if k < len(s0):
            c.append(_mk(v, [s0[k]] + L[1:]))
        if k < len(sl) and n >= 2:
            c.append(_mk(v, L[:-1] + [sl[k]]))
    c.append(_mk(v, sorted(L)))
    c.append(_mk(v, list(dict.fromkeys(L))))
    if n >= 2:
        c.append(_mk(v, [L[0], L[0]] + L[2:]))
    c.append(_mk(v, [e + " " for e in L]))
    c.append(_mk(v, []))
    return c


def _cur_nested(v, L, depth):
    n = len(L)
    proto = L[0]
    chunks = [list(e) for e in L]

    def W(cs):
        return _mk(v, [tuple(x) if isinstance(proto, tuple) else list(x) for x in cs])

    def cp():
        return [x[:] for x in chunks]

    c = []
    m = len(chunks[0])
    numeric = m >= 1 and all(len(e) == m for e in chunks) and all(
        all(_is_int(x) for x in e) for e in chunks)
    if numeric:
        c.append(W([[x + 1 for x in chunks[0]]] + chunks[1:]))
        b = cp()
        b[0][-1] += 1
        c.append(W(b))
        b = cp()
        b[0][0] -= 1
        c.append(W(b))
        if n >= 2:
            b = cp()
            b[1][0] = b[0][-1] - 1
            c.append(W(b))
            c.append(W([chunks[1], chunks[0]] + chunks[2:]))
        c.append(W([[x + 1 for x in e] for e in chunks]))
        if m >= 2:
            c.append(W([chunks[0][::-1]] + chunks[1:]))
        c.append(W(chunks[:-1]))
        c.append(W([chunks[0]] + chunks))
        c.append(_other(v, L))
        c.append(_mk(v, [_other(e, e) for e in L]))
        b = cp()
        b[-1][-1] += 1
        c.append(W(b))
        if m >= 2:
            b = cp()
            b[0][-1] = b[0][0]
            c.append(W(b))
        c.append(W([[x + 30 for x in e] for e in chunks]))
        c.append(W([[x + 60 for x in e] for e in chunks]))
        if m >= 2:
            last = chunks[-1]
            d = last[-1] - last[0]
            c.append(W(chunks + [[x + (d if d else 1) for x in last]]))
        b = cp()
        b[0][0] += 1
        c.append(W(b))
        c.append(_mk(v, []))
        b = cp()
        b[0][-1] -= 1
        c.append(W(b))
        c.append(W([[x - 1 for x in e] for e in chunks]))
        return c
    flat = [x for e in chunks for x in e]
    N = len(flat)
    k = max(len(e) for e in chunks)
    sizes = [len(e) for e in chunks]

    def bysizes(sz):
        res = []
        pos = 0
        for s in sz:
            res.append(flat[pos:pos + s])
            pos += s
        return res

    if n >= 2 and chunks[0]:
        t = cp()
        t[1] = [t[0][-1]] + t[1]
        t[0] = t[0][:-1]
        c.append(W(t))
    q, r = divmod(N, n)
    c.append(W(bysizes([q + 1 if i < r else q for i in range(n)])))
    c.append(W(bysizes([q + 1 if i >= n - r else q for i in range(n)])))
    c.append(W(bysizes(sizes[::-1])))
    if n >= 2 and chunks[1]:
        t = cp()
        t[0] = t[0] + [t[1][0]]
        t[1] = t[1][1:]
        c.append(W(t))
    if n >= 2:
        c.append(W([chunks[0] + chunks[1]] + chunks[2:]))
    if len(chunks[0]) >= 2:
        h = len(chunks[0]) // 2
        c.append(W([chunks[0][:h], chunks[0][h:]] + chunks[1:]))
    c.append(W(chunks + [[]]))
    c.append(W([flat]))
    if len(chunks[0]) >= 2:
        c.append(W([chunks[0][::-1]] + chunks[1:]))
    if n >= 2 and chunks[0] and chunks[1]:
        t = cp()
        t[0][-1], t[1][0] = t[1][0], t[0][-1]
        c.append(W(t))
    if chunks[-1]:
        t = cp()
        t[-1] = t[-1][:-1]
        c.append(W(t))
    if len(chunks[0]) >= 2:
        t = cp()
        t[0][1] = t[0][0]
        c.append(W(t))
    if chunks[0]:
        for mu in _uniq(chunks[0][0], _curated(chunks[0][0], depth + 1), 2):
            t = cp()
            t[0][0] = mu
            c.append(W(t))
    c.append(_other(v, L))
    c.append(_mk(v, [_other(e, e) for e in L]))
    if k > 1:
        c.append(W([flat[j:j + k - 1] for j in range(0, N, k - 1)]))
    if k >= 1:
        c.append(W([flat[j:j + k + 1] for j in range(0, N, k + 1)]))
    if n >= 2:
        c.append(W([chunks[1], chunks[0]] + chunks[2:]))
    c.append(W(chunks[:-1]))
    if chunks[-1]:
        for mu in _uniq(chunks[-1][-1], _curated(chunks[-1][-1], depth + 1), 1):
            t = cp()
            t[-1][-1] = mu
            c.append(W(t))
    c.append(W([[x] for x in flat]))
    return c


def _cur_generic(v, L, depth):
    n = len(L)
    struct = []
    if n >= 2:
        for i in range(n - 1):
            if L[i] != L[i + 1]:
                t = L[:]
                t[i], t[i + 1] = t[i + 1], t[i]
                struct.append(_mk(v, t))
                break
    struct += [_mk(v, L[:-1]), _mk(v, L + L[-1:]), _mk(v, L[::-1]), _other(v, L),
               _mk(v, []), _mk(v, L[1:])]
    elem = []
    e0 = _uniq(L[0], _curated(L[0], depth + 1), 6)
    el = _uniq(L[-1], _curated(L[-1], depth + 1), 6) if n > 1 else []
    for kk in range(6):
        if kk < len(e0):
            t = L[:]
            t[0] = e0[kk]
            elem.append(_mk(v, t))
        if kk < len(el):
            t = L[:]
            t[-1] = el[kk]
            elem.append(_mk(v, t))
    mid = []
    for i in range(1, min(n - 1, 8)):
        sub = _uniq(L[i], _curated(L[i], depth + 1), 2)
        for x in sub:
            t = L[:]
            t[i] = x
            mid.append(_mk(v, t))
    try:
        col = _column_variants(v, L, n)[:6]
    except Exception:
        col = []
    return _rr([elem, struct, col, mid], 80)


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
            n = len(L)
            if n == 0:
                return [_mk(v, [0]), _mk(v, [""]), _mk(v, [None]), _other(v, []), None, 0, "",
                        _mk(v, [[]]), _mk(v, [1]), _mk(v, [-1])]
            if all(_is_int(e) for e in L):
                return _cur_ints(v, L)
            if all(isinstance(e, str) for e in L):
                return _cur_strs(v, L)
            if all(isinstance(e, (list, tuple)) for e in L) and len(L[0]) > 0:
                inner = [x for e in L for x in e]
                if all(_is_int(x) for x in inner) or all(isinstance(x, str) for x in inner):
                    return _cur_nested(v, L, depth)
            return _cur_generic(v, L, depth)
    except Exception:
        return []
    return [None, 0, "", []]


def propose_alternatives(value) -> list:
    final = []
    seen = set()

    def take(items):
        for x in items:
            if len(final) >= _LIMIT:
                return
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

    try:
        take(_curated(value, 0))
    except Exception:
        pass
    if len(final) < _LIMIT:
        try:
            take(_props(value, 0, _CAP))
        except Exception:
            pass
    if len(final) < _LIMIT:
        take([None, 0, 1, -1, "", " ", [], (), True, False, "x", [None], 0.5, 10 ** 9])
    return final[:_LIMIT]
```

上一版沒有通過，原因如下：
- 題庫：只揭穿 17 個漏洞，門檻是 18 個

克羅賽量出這一版在公開題上漏掉的錯（「太深」表示最短也要走到接近每條題目的長度才看得出來，「不穩」表示換個種子就會漏）：
- 沒揭穿：lot-R4
- 沒揭穿：rituals-R3
# 召喚報告：propose_alternatives

- AI 來源：劇本模式（預先寫好的版本，沒有呼叫 AI）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 回傳一個 list
- R2 最多 500 個提案
- R3 每個提案都和原本的 value 不同（用 == 比較）

## 每次嘗試

### 第 1 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 精煉

- 大小 3401 → 1，保留原版

## 最終程式碼

```python
import math

_LIMIT = 500


def _is_seq(x):
    return isinstance(x, (list, tuple))


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _mk(like, items):
    if isinstance(like, tuple):
        return tuple(items)
    return list(items)


def _upd(v, path, f):
    if not path:
        return f(v)
    items = list(v)
    i = path[0]
    items[i] = _upd(items[i], path[1:], f)
    return _mk(v, items)


def _put(v, path, new):
    return _upd(v, path, lambda _old: new)


def _transfer(v, a, b, k):
    w = _upd(v, a, lambda x: x + k)
    return _upd(w, b, lambda x: x - k)


def _leaves(v, path=(), out=None, depth=0):
    if out is None:
        out = []
    if len(out) >= 64:
        return out
    if _is_seq(v):
        if depth < 8:
            for i, x in enumerate(v):
                _leaves(x, path + (i,), out, depth + 1)
    else:
        out.append((path, v))
    return out


def _nodes(v, path=(), out=None, depth=0):
    if out is None:
        out = []
    if len(out) >= 32 or depth >= 8:
        return out
    for i, x in enumerate(v):
        if _is_seq(x):
            out.append((path + (i,), x))
            _nodes(x, path + (i,), out, depth + 1)
    return out


def _map_num(v, f):
    if _is_seq(v):
        return _mk(v, [_map_num(x, f) for x in v])
    if _is_num(v):
        return f(v)
    return v


def _flip_types(v):
    if isinstance(v, tuple):
        return [_flip_types(x) for x in v]
    if isinstance(v, list):
        return tuple(_flip_types(x) for x in v)
    return v


def _scalar(v):
    if isinstance(v, bool):
        return [not v, None, 2, -1, str(v), str(v).lower(), "", 0 if v else 1]
    if isinstance(v, int):
        n = v
        return [n + 1, n - 1, 0, -n, -1, 1, n * 2, n // 2, n + 10, n - 10,
                n + 2, n - 2, n * 10, n // 10, n + 100, n - 100, n + 5, n - 5,
                n + 1000, n * 3, n + 0.5, n - 0.5, 10 ** 9, -(10 ** 9),
                str(n), None, True, False, n + 7, n + 30, n + 60, n - 60,
                24, 60, 100, 1440, n * 2 + 1, 2 ** 31, float(n) + 0.25, n - 1000]
    if isinstance(v, float):
        x = v
        out = [None, str(x), float("inf"), float("-inf"), 0.0, -1.0, 1.0]
        if math.isfinite(x):
            out = [x + 1, x - 1, 0.0, -x, x * 2, x / 2, x + 0.5, x - 0.5,
                   x + 0.1, x - 0.1, x + 0.01, x - 0.01, float(round(x)),
                   int(x), x * 10, x / 10, float("inf"), float("-inf"),
                   None, str(x), x + 100, -1.0, 1.0, x + 1e-9, x - 100,
                   math.floor(x) + 0.0, math.ceil(x) + 0.0]
        return out
    if isinstance(v, str):
        s = v
        out = [s + "x", "", s[:-1], s[1:], s.upper(), s.lower(), s.swapcase(),
               s[::-1], s + s, " " + s, s + " ", s.strip(), "x", None,
               s + "0", "0" + s, s.title(), s.replace(" ", ""),
               s.replace(":", ""), s + "!", "?" * max(1, len(s)),
               "a" * (len(s) + 1), 0]
        digits = [i for i, c in enumerate(s) if c.isdigit()]
        for i in digits[:8]:
            d = int(s[i])
            out.append(s[:i] + str((d + 1) % 10) + s[i + 1:])
            out.append(s[:i] + str((d + 9) % 10) + s[i + 1:])
            out.append(s[:i] + "9" + s[i + 1:])
        others = [i for i, c in enumerate(s) if not c.isdigit()]
        for i in others[:3]:
            c = s[i]
            out.append(s[:i] + chr(ord(c) + 1) + s[i + 1:])
        if s:
            out.append(s[0])
            out.append(s[:len(s) // 2])
            out.append(s[0] + s)
            out.append(s.replace("-", "/"))
        t = s.strip()
        if t.lstrip("-").isdigit() and t.lstrip("-"):
            k = int(t)
            out.append(k)
            out.append(str(k + 1))
            out.append(str(k - 1))
            out.append(str(-k))
        return out
    if v is None:
        return [0, "", [], (), False, 1, -1, "None", 0.0, [None], "null"]
    return [None, 0, "", []]


def _seq_props(v):
    L = list(v)
    n = len(L)
    out = []
    add = out.append
    leaves = _leaves(v)
    nums = [(p, x) for p, x in leaves if _is_num(x)]
    npaths = [p for p, _ in nums][:12]
    vals = dict(nums)
    nodes = _nodes(v)

    adj = []
    m = len(npaths)
    for i in range(m - 1):
        adj.append((npaths[i], npaths[i + 1]))
        adj.append((npaths[i + 1], npaths[i]))
    if m > 2:
        adj.append((npaths[0], npaths[-1]))
        adj.append((npaths[-1], npaths[0]))
    allpairs = []
    for i in range(m):
        for j in range(m):
            if i != j:
                pr = (npaths[i], npaths[j])
                if pr not in adj:
                    allpairs.append(pr)

    def run(fn):
        try:
            fn()
        except Exception:
            pass

    def quick_leaf():
        for p, x in leaves[:24]:
            for c in _scalar(x)[:2]:
                add(_put(v, p, c))

    def transfer_one():
        for a, b in adj:
            add(_transfer(v, a, b, 1))

    def structural():
        add(_mk(v, []))
        if n:
            add(_mk(v, L[:-1]))
            add(_mk(v, L[1:]))
            add(_mk(v, L + [L[-1]]))
            add(_mk(v, [L[0]] + L))
        add(_mk(v, L[::-1]))
        if isinstance(v, tuple):
            add(list(L))
        else:
            add(tuple(L))
        add(_flip_types(v))
        for i in range(min(n - 1, 10)):
            M = L[:]
            M[i], M[i + 1] = M[i + 1], M[i]
            add(_mk(v, M))
        if n > 2:
            M = L[:]
            M[0], M[-1] = M[-1], M[0]
            add(_mk(v, M))
        if n > 1:
            add(_mk(v, L[1:] + L[:1]))
            add(_mk(v, L[-1:] + L[:-1]))
        add(None)

    def sorts():
        try:
            add(_mk(v, sorted(L)))
        except Exception:
            pass
        try:
            add(_mk(v, sorted(L, reverse=True)))
        except Exception:
            pass

    def transfer_extreme(pairs):
        for a, b in pairs:
            xb = vals[b]
            add(_transfer(v, a, b, xb + 1))
            add(_transfer(v, a, b, xb))
        for a, b in pairs[:4]:
            add(_transfer(v, a, b, 0.5))
            add(_transfer(v, a, b, 10))
            xb = vals[b]
            add(_transfer(v, a, b, xb // 2 if isinstance(xb, int) else xb / 2))

    def node_ops():
        for p, node in nodes[:12]:
            for k in (1, -1):
                add(_upd(v, p, lambda s, k=k: _map_num(s, lambda x: x + k)))
        for p, node in nodes[:12]:
            add(_upd(v, p, lambda s: _mk(s, list(s)[::-1])))
            if len(node) >= 2:
                def sw(s):
                    t = list(s)
                    t[0], t[1] = t[1], t[0]
                    return _mk(s, t)
                add(_upd(v, p, sw))

    def global_maps():
        fs = [lambda x: x + 1, lambda x: x - 1, lambda x: x * 2,
              lambda x: 0, lambda x: -x, lambda x: x // 2,
              lambda x: x + 60, lambda x: x * 10, lambda x: x + 0.5]
        for f in fs:
            add(_map_num(v, f))

    def element_ops():
        for i in range(min(n, 12)):
            add(_mk(v, L[:i] + L[i + 1:]))
        for i in range(min(n, 8)):
            add(_mk(v, L[:i + 1] + [L[i]] + L[i + 1:]))
        add(_mk(v, L + [0]))
        add(_mk(v, L + [None]))
        if n:
            last = L[-1]
            if _is_seq(last):
                add(_mk(v, L + [_map_num(last, lambda x: x + 1)]))
            elif _is_num(last):
                add(_mk(v, L + [last + 1]))
            add(_mk(v, [L[0]] * n))
            add(_mk(v, [L[-1]] * n))
        add([v])
        uniq = []
        for x in L:
            if x not in uniq:
                uniq.append(x)
        add(_mk(v, uniq))

    def node_struct():
        for p, node in nodes[:12]:
            t = list(node)
            add(_put(v, p, _mk(node, [])))
            if t:
                add(_put(v, p, _mk(node, t[:-1])))
                add(_put(v, p, _mk(node, t + [t[-1]])))
            add(_put(v, p, _flip_types(node)))
            add(_put(v, p, None))

    def more_shifts():
        for k in (10, -10, 60, -60, 30, 100, -100, 1000):
            for p, node in nodes[:12]:
                add(_upd(v, p, lambda s, k=k: _map_num(s, lambda x: x + k)))

    def transfer_all():
        for a, b in allpairs:
            add(_transfer(v, a, b, 1))
        transfer_extreme(allpairs)

    def leaf_full():
        lists = [_scalar(x)[2:] for _, x in leaves[:24]]
        paths = [p for p, _ in leaves[:24]]
        depth = max([len(c) for c in lists] + [0])
        for idx in range(depth):
            for p, cands in zip(paths, lists):
                if idx < len(cands):
                    add(_put(v, p, cands[idx]))

    run(quick_leaf)
    run(transfer_one)
    run(structural)
    run(sorts)
    run(lambda: transfer_extreme(adj))
    run(node_ops)
    run(global_maps)
    run(element_ops)
    run(node_struct)
    run(more_shifts)
    run(transfer_all)
    run(leaf_full)
    return out


def propose_alternatives(value) -> list:
    try:
        if _is_seq(value):
            cands = _seq_props(value)
            cands += [0, "", -1]
        else:
            cands = _scalar(value) + [[value], (value,), [], None]
    except Exception:
        cands = [None, 0, "", [], -1, "x"]
    out = []
    seen = set()
    for c in cands:
        try:
            if c == value:
                continue
            key = repr(c)
        except Exception:
            continue
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
        if len(out) >= _LIMIT:
            break
    return out
```

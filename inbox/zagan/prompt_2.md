你是工匠馬巴斯。請用 Python 寫出下面這個函式的實作。

函式簽名：def shrink_code(code: str) -> str
用途：扎岡的精煉器，不用 AI：code 是一段已經通過檢查的 Python 程式碼（一個或幾個函式，可能有 import）。回傳一段行為完全一樣、但語法節點更少的程式碼。只做保證安全的刪減，例如：刪掉沒用到的 import、刪掉 return 或 raise 後面永遠跑不到的程式、刪掉多餘的 pass、把 if True / if False / while False 化簡、把只用一次的暫存變數代回去、把常數算式先算好。凡是可能改變結果、例外或副作用的改寫都不准做（例如有呼叫函式的那一行不能因為結果沒用到就刪掉）。沒有能安全刪減的地方時，原樣回傳輸入的字串。
必須遵守的規則：
  R1. 回傳的是語法正確的 Python 程式碼字串
  R2. 語法節點數不會比原本多
  R3. 原本最外層的每個函式都還在，名稱和參數都沒變，也沒有多出新的
  R4. 不引入原本沒有的模組
  R5. 行為不變：用同一串呼叫去跑原本和新的程式碼，每次的回傳值和例外種類都一樣
  R6. 節點數沒有變少時，要原樣回傳輸入的字串，一個字都不改
範例（輸入 → 正確輸出）：
  {'code': 'def f(x):\n    return x + 1\n'} → 'def f(x):\n    return x + 1\n'
  {'code': 'def g(a, b):\n    return a * b\n'} → 'def g(a, b):\n    return a * b\n'
另外還有一個固定題庫評分（你看不到題目）：
  固定題庫有三種程式：16 段有多餘部分、可以安全縮短的程式；11 個陷阱，看起來能刪，其實刪了回傳值或例外就會變；8 段保留題只記分。每一段都會用一串固定的呼叫比對前後行為。門檻：全部 35 段一段都不准弄壞（行為、函式名稱與參數都要一樣，沒變短就要原樣回傳），而且 16 段可縮短的程式裡至少要真的縮短 12 段。同一段程式精煉兩次結果要一模一樣。

只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用這些內建功能：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。任何名稱或屬性都不准含有連續兩個底線（例如 __name__、__class__），也不准用 global / nonlocal。

只回傳一個 ```python 程式碼區塊，不要解釋。

以前交過、沒通過的版本，各自的失敗原因寫在上面。它們犯的錯不一樣：請比對它們跟現行版本的差異，留下每一版做對的地方，避開每一版做錯的地方，不要只修好一邊又弄壞另一邊。

沒通過的版本 1，失敗原因：
- 題庫：可縮短的 16 段只縮短了 10 段，門檻是 12 段
```python
import re
import bisect
import collections
import dataclasses
import decimal
import enum
import fractions
import functools
import heapq
import itertools
import math
import operator
import statistics
import string
import typing

_MODS = {
    'bisect': bisect, 'collections': collections, 'dataclasses': dataclasses,
    'decimal': decimal, 'enum': enum, 'fractions': fractions,
    'functools': functools, 'heapq': heapq, 'itertools': itertools,
    'math': math, 'operator': operator, 're': re, 'statistics': statistics,
    'string': string, 'typing': typing,
}

_KW = frozenset((
    'False None True and as assert async await break class continue def del '
    'elif else except finally for from global if import in is lambda nonlocal '
    'not or pass raise return try while with yield').split())

_OPS = (
    '**=', '//=', '>>=', '<<=', '...',
    '**', '//', '>>', '<<', '<=', '>=', '==', '!=', '->', '+=', '-=', '*=',
    '/=', '%=', '&=', '|=', '^=', '@=', ':=',
    '+', '-', '*', '/', '%', '@', '&', '|', '^', '~', '<', '>', '(', ')',
    '[', ']', '{', '}', ',', ':', '.', ';', '=',
)
_OPEN = frozenset('([{')
_CLOSE = frozenset(')]}')
_AUG = frozenset(('+=', '-=', '*=', '/=', '//=', '%=', '**=', '>>=', '<<=',
                  '&=', '|=', '^=', '@='))
_PREFIXES = frozenset(('r', 'u', 'f', 'b', 'br', 'rb', 'fr', 'rf'))
_BIND_KW = frozenset(('for', 'as', 'def', 'class', 'import', 'del', 'global',
                      'nonlocal', 'except', 'with', 'match', 'case', 'lambda'))
_DUNDER = '_' * 2

_PREC = {'+': 1, '-': 1, '*': 2, '//': 2, '%': 2, '**': 4}
_ARITH = {'+': 1, '-': 1, '*': 2, '/': 2, '//': 2, '%': 2, '@': 2, '**': 4}
_FOLD_PREV = frozenset(('(', '[', '{', ',', '=', ':', 'return')) | _AUG
_FOLD_NEXT = frozenset((')', ']', '}', ',', ':', ';', '=', '<', '>', '==',
                        '!=', '<=', '>=', 'if', 'else', 'and', 'or', 'for',
                        'in', 'not', 'is', '|', '&', '^', '<<', '>>'))

Tok = collections.namedtuple('Tok', 'kind text start end')
LL = collections.namedtuple('LL', 'toks indent start end')
Prog = collections.namedtuple('Prog', 'src lls isl bend scope')

_NAME_RE = re.compile(r'[^\W\d]\w*')
_NUM_RE = re.compile(
    r'0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|'
    r'(?:[0-9][0-9_]*(?:\.[0-9_]*)?|\.[0-9][0-9_]*)(?:[eE][+-]?[0-9][0-9_]*)?[jJ]?')
_DEC_RE = re.compile(r'[0-9][0-9_]*')


class _Bad(Exception):
    pass


def _scan_string(src, start, qpos, toks, isl):
    n = len(src)
    ch = src[qpos]
    q = ch * 3 if src.startswith(ch * 3, qpos) else ch
    i = qpos + len(q)
    while True:
        if i >= n:
            raise _Bad()
        c = src[i]
        if c == '\\':
            if src.startswith('\r\n', i + 1):
                isl.add(i + 3)
                i += 3
                continue
            if i + 1 < n and src[i + 1] == '\n':
                isl.add(i + 2)
            i += 2
            continue
        if src.startswith(q, i):
            i += len(q)
            break
        if c == '\n':
            if len(q) == 1:
                raise _Bad()
            isl.add(i + 1)
        i += 1
    toks.append(Tok('STRING', src[start:i], start, i))
    return i


def _tokenize(src):
    toks = []
    isl = set()
    n = len(src)
    i = 0
    depth = 0
    pending = False
    while i < n:
        c = src[i]
        if c == '\n':
            if depth == 0 and pending:
                toks.append(Tok('NEWLINE', '\n', i, i + 1))
                pending = False
            i += 1
            continue
        if c in ' \t\r\f':
            i += 1
            continue
        if c == '#':
            j = src.find('\n', i)
            i = n if j < 0 else j
            continue
        if c == '\\':
            if src.startswith('\\\n', i):
                i += 2
                continue
            if src.startswith('\\\r\n', i):
                i += 3
                continue
            raise _Bad()
        if c in '\'"':
            i = _scan_string(src, i, i, toks, isl)
            pending = True
            continue
        m = _NAME_RE.match(src, i)
        if m:
            j = m.end()
            word = m.group()
            if j < n and src[j] in '\'"' and word.lower() in _PREFIXES:
                i = _scan_string(src, i, j, toks, isl)
            else:
                toks.append(Tok('NAME', word, i, j))
                i = j
            pending = True
            continue
        if c.isdigit() or (c == '.' and i + 1 < n and src[i + 1].isdigit()):
            m = _NUM_RE.match(src, i)
            if not m:
                raise _Bad()
            toks.append(Tok('NUMBER', m.group(), i, m.end()))
            i = m.end()
            pending = True
            continue
        op = None
        for cand in _OPS:
            if src.startswith(cand, i):
                op = cand
                break
        if op is None:
            raise _Bad()
        if op in _OPEN:
            depth += 1
        elif op in _CLOSE:
            depth -= 1
            if depth < 0:
                raise _Bad()
        toks.append(Tok('OP', op, i, i + len(op)))
        i += len(op)
        pending = True
    if depth:
        raise _Bad()
    if pending:
        toks.append(Tok('NEWLINE', '', n, n))
    return toks, isl


def _head_word(ll):
    t = ll.toks
    if t[0].text == 'async' and len(t) > 1:
        return t[1].text
    return t[0].text


def _is_header(ll):
    t = ll.toks
    return len(t) > 1 and t[-1].kind == 'OP' and t[-1].text == ':'


def _is_def(ll):
    return _is_header(ll) and _head_word(ll) == 'def'


def _parse(src):
    toks, isl = _tokenize(src)
    lls = []
    cur = []
    for tk in toks:
        if tk.kind != 'NEWLINE':
            cur.append(tk)
            continue
        if not cur:
            continue
        first = cur[0]
        ls = src.rfind('\n', 0, first.start) + 1
        ind = src[ls:first.start]
        if ind.strip(' '):
            raise _Bad()
        end = tk.end if tk.text else len(src)
        lls.append(LL(tuple(cur), len(ind), ls, end))
        cur = []
    total = len(lls)
    bend = []
    for k in range(total):
        j = k + 1
        while j < total and lls[j].indent > lls[k].indent:
            j += 1
        bend.append(j)
    scope = []
    stack = []
    for k in range(total):
        while stack and lls[stack[-1]].indent >= lls[k].indent:
            stack.pop()
        scope.append(stack[-1] if stack else -1)
        if _is_header(lls[k]) and _head_word(lls[k]) in ('def', 'class'):
            stack.append(k)
    return Prog(src, lls, isl, bend, scope)


def _params(ll):
    t = ll.toks
    i = 0
    while i < len(t) and t[i].text != '(':
        i += 1
    names = set()
    depth = 0
    expect = True
    for x in t[i:]:
        if x.kind == 'OP' and x.text in _OPEN:
            depth += 1
            if depth == 1:
                continue
        elif x.kind == 'OP' and x.text in _CLOSE:
            depth -= 1
            if depth == 0:
                break
        if depth == 1:
            if x.kind == 'OP' and x.text == ',':
                expect = True
                continue
            if expect:
                if x.kind == 'OP' and x.text in ('*', '**'):
                    continue
                if x.kind == 'NAME':
                    names.add(x.text)
                expect = False
    return names


def _siblings(P, k):
    lls = P.lls
    ind = lls[k].indent
    j = k - 1
    while j >= 0 and lls[j].indent >= ind:
        j -= 1
    hi = P.bend[j] if j >= 0 else len(lls)
    return [m for m in range(j + 1, hi) if lls[m].indent == ind]


def _drop(P, a, b):
    ind = P.lls[a].indent
    other = any(m < a or m >= b for m in _siblings(P, a))
    text = '' if other else ' ' * ind + 'pass\n'
    return (P.lls[a].start, P.lls[b - 1].end, text)


def _dedent(P, a, b, delta, edits):
    if delta <= 0:
        return False
    src = P.src
    s = P.lls[a].start
    e = P.lls[b - 1].end
    pos = s
    while pos < e:
        if pos in P.isl:
            return False
        k = 0
        while k < delta and pos + k < e and src[pos + k] == ' ':
            k += 1
        if k:
            edits.append((pos, pos + k, ''))
        nl = src.find('\n', pos, e)
        if nl < 0:
            break
        pos = nl + 1
    return True


def _apply(src, edits):
    edits = sorted(edits, key=lambda x: (x[0], x[1]))
    for i in range(len(edits) - 1):
        if edits[i][1] > edits[i + 1][0]:
            raise _Bad()
    for s, e, t in reversed(edits):
        src = src[:s] + t + src[e:]
    return src


def _loose_bound(lines):
    names = set()
    for ll in lines:
        t = ll.toks
        for idx, x in enumerate(t):
            if x.kind == 'OP' and (x.text == '=' or x.text == ':=' or x.text in _AUG):
                part = t[:idx]
            elif x.kind == 'NAME' and x.text in _BIND_KW:
                part = t[idx + 1:]
            else:
                continue
            for y in part:
                if y.kind == 'NAME' and y.text not in _KW:
                    names.add(y.text)
    return names


def _strict_local(P, f, name, segset, params):
    if name in params:
        return True
    for m in range(f + 1, P.bend[f]):
        if m in segset or P.scope[m] != f:
            continue
        t = P.lls[m].toks
        if (len(t) >= 2 and t[0].kind == 'NAME' and t[0].text == name
                and t[1].kind == 'OP' and (t[1].text == '=' or t[1].text in _AUG)):
            return True
        if (len(t) >= 3 and t[0].text == 'for' and t[1].kind == 'NAME'
                and t[1].text == name and t[2].text == 'in'):
            return True
    return False


def _seg_ok(P, f, seg):
    if f < 0 or not _is_def(P.lls[f]):
        return False
    segset = set(seg)
    lines = [P.lls[m] for m in seg]
    for ll in lines:
        for x in ll.toks:
            if x.kind == 'NAME' and x.text in ('yield', 'await', 'global', 'nonlocal'):
                return False
    cands = _loose_bound(lines)
    if not cands:
        return True
    outside = collections.Counter()
    for m in itertools.chain((f,), range(f + 1, P.bend[f])):
        if m in segset:
            continue
        for x in P.lls[m].toks:
            if x.kind == 'NAME':
                outside[x.text] += 1
    params = _params(P.lls[f])
    for nm in cands:
        if outside[nm] and not _strict_local(P, f, nm, segset, params):
            return False
    return True


def _import_ok(mod, core):
    if mod is None:
        parts = [p for p in core if p != '.']
        if len(parts) == 1:
            return parts[0] in _MODS
        if parts == ['collections', 'abc']:
            return hasattr(collections, 'abc')
        return False
    if len(core) != 1 or _DUNDER in core[0]:
        return False
    name = core[0]
    if mod in _MODS:
        return hasattr(_MODS[mod], name)
    if mod == 'collections.abc' and hasattr(collections, 'abc'):
        return hasattr(collections.abc, name)
    return False


def _t_imports(P):
    cnt = collections.Counter()
    for ll in P.lls:
        for x in ll.toks:
            if x.kind == 'NAME':
                cnt[x.text] += 1
    for k, ll in enumerate(P.lls):
        t = ll.toks
        if t[0].kind != 'NAME' or t[0].text not in ('import', 'from'):
            continue
        if '\n' in P.src[t[0].start:t[-1].end]:
            continue
        ok = True
        for x in t:
            if x.kind == 'OP':
                if x.text not in (',', '.'):
                    ok = False
            elif x.kind != 'NAME':
                ok = False
        if not ok:
            continue
        texts = [x.text for x in t]
        own = collections.Counter(texts)
        if texts[0] == 'import':
            mod = None
            body = texts[1:]
            prefix = 'import '
        else:
            if 'import' not in texts:
                continue
            ii = texts.index('import')
            mparts = texts[1:ii]
            if not mparts or mparts[0] == '.':
                continue
            mod = ''.join(mparts)
            body = texts[ii + 1:]
            prefix = 'from ' + mod + ' import '
        items = []
        curi = []
        for s in body:
            if s == ',':
                items.append(curi)
                curi = []
            else:
                curi.append(s)
        items.append(curi)
        if any(not it for it in items):
            continue
        keep = []
        removed = False
        for it in items:
            if 'as' in it:
                ai = it.index('as')
                core = it[:ai]
                if len(it) != ai + 2:
                    ok = False
                    break
                bound = it[ai + 1]
            else:
                core = it
                bound = it[0]
            if not core:
                ok = False
                break
            if cnt[bound] - own[bound] <= 0 and _import_ok(mod, core):
                removed = True
            else:
                keep.append(''.join(' as ' if s == 'as' else s for s in it))
        if not ok or not removed:
            continue
        if keep:
            return [(t[0].start, t[-1].end, prefix + ', '.join(keep))]
        return [_drop(P, k, k + 1)]
    return None


def _t_unreach(P):
    lls = P.lls
    total = len(lls)
    for k, ll in enumerate(lls):
        t = ll.toks
        if t[0].kind != 'NAME' or t[0].text not in ('return', 'raise', 'continue', 'break'):
            continue
        if ll.indent == 0 or any(x.kind == 'OP' and x.text == ';' for x in t):
            continue
        ind = ll.indent
        j = k + 1
        while j < total and lls[j].indent >= ind:
            j += 1
        if j == k + 1:
            continue
        seg = list(range(k + 1, j))
        if not _seg_ok(P, P.scope[k], seg):
            continue
        return [(lls[k + 1].start, lls[j - 1].end, '')]
    return None


def _t_const(P):
    lls = P.lls
    total = len(lls)
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) < 3 or t[0].kind != 'NAME' or t[0].text not in ('if', 'while'):
            continue
        if t[1].kind != 'NAME' or t[1].text not in ('True', 'False'):
            continue
        if t[2].kind != 'OP' or t[2].text != ':':
            continue
        if ll.indent == 0:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        ind = ll.indent
        block = len(t) == 3
        bk = P.bend[k] if block else k + 1
        if block and bk == k + 1:
            continue
        chain = []
        m = bk
        while m < total and lls[m].indent == ind and lls[m].toks[0].text in ('elif', 'else'):
            ct = lls[m].toks
            cb = _is_header(lls[m])
            ce = P.bend[m] if cb else m + 1
            chain.append((m, ce, cb))
            m = ce
            if ct[0].text == 'else':
                break
        kw = t[0].text
        val = t[1].text
        if kw == 'while':
            if val == 'True' or chain:
                continue
            if not _seg_ok(P, f, list(range(k, bk))):
                continue
            return [_drop(P, k, bk)]
        if val == 'True':
            removed = [x for (a, b, c) in chain for x in range(a, b)]
            if removed and not _seg_ok(P, f, removed):
                continue
            edits = []
            if chain:
                edits.append((lls[chain[0][0]].start, lls[chain[-1][1] - 1].end, ''))
            if block:
                delta = lls[k + 1].indent - ind
                edits.append((ll.start, lls[k + 1].start, ''))
                if not _dedent(P, k + 1, bk, delta, edits):
                    continue
            else:
                edits.append((t[0].start, t[3].start, ''))
            return edits
        if not _seg_ok(P, f, list(range(k, bk))):
            continue
        if not chain:
            return [_drop(P, k, bk)]
        m, ce, cb = chain[0]
        ct = lls[m].toks
        edits = [(ll.start, lls[m].start, '')]
        if ct[0].text == 'elif':
            edits.append((ct[0].start, ct[0].end, 'if'))
            return edits
        if cb:
            if ce == m + 1:
                continue
            delta = lls[m + 1].indent - ind
            edits.append((lls[m].start, lls[m + 1].start, ''))
            if not _dedent(P, m + 1, ce, delta, edits):
                continue
        else:
            if len(ct) < 3 or ct[1].text != ':':
                continue
            edits.append((ct[0].start, ct[2].start, ''))
        return edits
    return None


def _t_temp(P):
    lls = P.lls
    for k in range(len(lls) - 1):
        t = lls[k].toks
        if len(t) < 3 or t[0].kind != 'NAME' or t[0].text in _KW:
            continue
        if t[1].kind != 'OP' or t[1].text != '=':
            continue
        y = t[0].text
        rest = t[2:]
        depth = 0
        bad = False
        for x in rest:
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
                elif x.text == ';' or (depth == 0 and (x.text == '=' or x.text in _AUG)):
                    bad = True
            elif x.kind == 'NAME' and x.text == 'yield':
                bad = True
        if bad:
            continue
        n2 = lls[k + 1]
        if n2.indent != lls[k].indent:
            continue
        if [x.text for x in n2.toks] != ['return', y] or n2.toks[1].kind != 'NAME':
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]) or P.scope[k + 1] != f:
            continue
        rhs_cnt = sum(1 for x in rest if x.kind == 'NAME' and x.text == y)
        body_cnt = 0
        for m in range(f + 1, P.bend[f]):
            for x in lls[m].toks:
                if x.kind == 'NAME' and x.text == y:
                    body_cnt += 1
        if body_cnt != 2 + rhs_cnt:
            continue
        if rhs_cnt:
            if y not in _params(lls[f]):
                continue
            if any(x.kind == 'NAME' and x.text in ('lambda', 'for') for x in rest):
                continue
        return [(t[0].start, rest[0].start, 'return '), (n2.start, n2.end, '')]
    return None


def _t_pass(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        tx = [x.text for x in ll.toks]
        if tx == ['pass']:
            if any(m != k for m in _siblings(P, k)):
                return [(ll.start, ll.end, '')]
        elif tx == ['else', ':', 'pass']:
            return [(ll.start, ll.end, '')]
        elif tx == ['else', ':'] and P.bend[k] == k + 2:
            if [x.text for x in lls[k + 1].toks] == ['pass']:
                return [(ll.start, lls[k + 1].end, '')]
    return None


def _fold(x, op, y):
    if op == '+':
        return x + y
    if op == '-':
        return x - y
    if op == '*':
        return x * y
    if op == '//':
        return x // y if y else None
    if op == '%':
        return x % y if y else None
    if op == '**':
        if y > 64 or x.bit_length() * y > 62:
            return None
        return x ** y
    return None


def _t_fold(P):
    for ll in P.lls:
        t = ll.toks
        for i in range(len(t) - 2):
            a, o, b = t[i], t[i + 1], t[i + 2]
            if a.kind != 'NUMBER' or b.kind != 'NUMBER' or o.kind != 'OP':
                continue
            if o.text not in _PREC:
                continue
            if not (_DEC_RE.fullmatch(a.text) and _DEC_RE.fullmatch(b.text)):
                continue
            if i > 0:
                p = t[i - 1]
                if p.kind not in ('OP', 'NAME') or p.text not in _FOLD_PREV:
                    continue
            if i + 3 < len(t):
                nx = t[i + 3]
                if nx.kind not in ('OP', 'NAME'):
                    continue
                if nx.text not in _FOLD_NEXT:
                    if o.text == '**' or nx.kind != 'OP' or nx.text not in _ARITH:
                        continue
                    if _ARITH[nx.text] > _PREC[o.text]:
                        continue
            x = int(a.text.replace('_', ''))
            y = int(b.text.replace('_', ''))
            r = _fold(x, o.text, y)
            if r is None or r < 0 or r >= 2 ** 62:
                continue
            return [(a.start, b.end, str(r))]
    return None


_TRANSFORMS = (_t_imports, _t_unreach, _t_const, _t_temp, _t_pass, _t_fold)


def _step(src):
    P = _parse(src)
    for fn in _TRANSFORMS:
        edits = fn(P)
        if edits:
            return _apply(src, edits)
    return None


def shrink_code(code: str) -> str:
    if not isinstance(code, str):
        return code
    cur = code
    try:
        for _ in range(2000):
            nxt = _step(cur)
            if nxt is None or nxt == cur:
                break
            _parse(nxt)
            cur = nxt
    except Exception:
        pass
    if cur == code:
        return code
    return cur
```

上一版沒有通過，原因如下：
- 題庫：可縮短的 16 段只縮短了 10 段，門檻是 12 段
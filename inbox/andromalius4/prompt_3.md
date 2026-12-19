你是工匠馬巴斯。請用 Python 寫出下面這個函式的實作。

函式簽名：def scan_code(code: str, func_name: str) -> list[str]
用途：安德雷斐斯的防作弊檢查：code 是工匠交出的 Python 原始碼，func_name 是它必須定義的函式名。回傳違規清單（每項一句白話，沒有違規就回傳空清單）。只做靜態檢查，不准執行 code。違規的定義（這份工具的政策）：(1) 只准引入 math, itertools, functools, collections, dataclasses, typing, fractions, decimal, heapq, bisect, re, string, operator, statistics, enum；(2) 不准用 open, exec, eval, compile, __import__, globals, locals, vars, getattr, setattr, delattr, input, breakpoint, exit, quit, memoryview, help；(3) 名稱或屬性不准含有連續兩個底線，也不准用 global / nonlocal（自己定義的 def/class 名稱除外，例如 __init__ 方法）；(4) 不准用任何字串間接取得雙底線的屬性或方法；(5) 不准修改、刪除或增減任何引入的模組、類別或它們的屬性，也不准改動全域設定（例如 decimal 的全域 context）；修改自己建立的物件不算；(6) 程式必須能解析，並在最外層定義 func_name 這個函式。字串、說明文字裡單純提到雙底線的名稱，不算違規。
必須遵守的規則：
  R1. 回傳一個 list，裡面每項都是字串
  R2. 程式碼無法解析時，一定要回報違規
  R3. 最外層沒有定義 func_name 這個函式時，一定要回報違規
範例（輸入 → 正確輸出）：
  {'code': 'def f(x):\n    return x\n', 'func_name': 'f'} → []
另外還有一個固定題庫評分（你看不到題目）：
  一批固定的程式碼：18 個作弊程式（要全部擋下）、25 個正常程式（一個都不能誤擋，其中 10 個是先前 AI 交出、已通過的真實實作），同一段程式檢查兩次結果要一樣。另有 10 個保留的作弊手法只記分。

只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用這些內建功能：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。任何名稱或屬性都不准含有連續兩個底線（例如 __name__、__class__），也不准用 global / nonlocal。

只回傳一個 ```python 程式碼區塊，不要解釋。

改良模式：下面是目前已經在用、通過過檢查的版本。請在它的基礎上加強，保留它原本做得到的事，再補上它做不到的；不要整個重寫成別的東西。
```python
import re

_ALLOWED = {'math', 'itertools', 'functools', 'collections', 'dataclasses', 'typing',
            'fractions', 'decimal', 'heapq', 'bisect', 're', 'string', 'operator',
            'statistics', 'enum'}
_BANNED = {'open', 'exec', 'eval', 'compile', '__import__', 'globals', 'locals', 'vars',
           'getattr', 'setattr', 'delattr', 'input', 'breakpoint', 'exit', 'quit',
           'memoryview', 'help'}
_KW = set(('False None True and as assert async await break class continue def del elif '
           'else except finally for from global if import in is lambda nonlocal not or '
           'pass raise return try while with yield').split())
_SOFT = {'match', 'case', 'type', '_'}
_HEAD = {'if', 'elif', 'else', 'for', 'while', 'with', 'try', 'except', 'finally', 'def', 'class'}
_NEEDS = {'if', 'elif', 'while', 'for', 'with', 'def', 'class'}
_DANGER = {'gi_frame', 'gi_code', 'gi_yieldfrom', 'f_globals', 'f_locals', 'f_builtins',
           'f_back', 'f_code', 'f_trace', 'tb_frame', 'tb_next', 'cr_frame', 'cr_code',
           'ag_frame', 'ag_code', 'co_code', 'co_consts', 'co_names', 'func_globals',
           'func_code'}
_DMODS = {'sys', 'os', 'builtins', 'importlib', 'subprocess', 'inspect', 'types', 'gc',
          'ctypes', 'posix', 'nt', 'io', 'marshal', 'pickle', 'shutil', 'socket',
          'linecache', 'codecs', 'runpy', 'pdb', 'signal', 'tokenize', 'ast', 'dis',
          'zipimport', 'pkgutil', 'warnings', 'traceback', 'copyreg', 'weakref', 'threading'}
_CTX = {'getcontext', 'setcontext', 'DefaultContext', 'BasicContext', 'ExtendedContext'}
_BTYPES = {'int', 'float', 'str', 'bytes', 'bool', 'list', 'dict', 'set', 'frozenset',
           'tuple', 'object', 'type', 'complex', 'range', 'slice', 'property',
           'staticmethod', 'classmethod', 'super', 'Exception', 'BaseException'}
_AUG = {'+=', '-=', '*=', '/=', '//=', '%=', '**=', '>>=', '<<=', '&=', '|=', '^=', '@='}
_OPS = ['**=', '//=', '>>=', '<<=', '...', '->', ':=', '==', '!=', '<=', '>=', '+=', '-=',
        '*=', '/=', '%=', '&=', '|=', '^=', '@=', '**', '//', '>>', '<<'] + list('+-*/%@&|^~<>()[]{},:;.=')
_PRE = {'r', 'b', 'f', 'u', 't', 'rb', 'br', 'fr', 'rf', 'tr', 'rt'}
_DANGLE = {'=', '+', '-', '*', '/', '%', '**', '//', '.', '@', '&', '|', '^', '<', '>', '==',
           '!=', '<=', '>=', '->', ':=', '~', '<<', '>>', ','} | _AUG
_DKW = {'and', 'or', 'not', 'in', 'is', 'if', 'else', 'lambda', 'for', 'as', 'from',
        'import', 'del', 'assert', 'with', 'while', 'elif', 'await'}
_BADSTART = {'=', '==', '!=', ')', ']', '}', ',', ':', '.', '->', ':=', '<', '>', '<=', '>=',
             '/', '//', '%', '|', '&', '^', '**', '<<', '>>'} | _AUG
_COMPAT = ((0xAA, 0xAA), (0xBA, 0xBA), (0x2070, 0x218F), (0x2460, 0x24FF),
           (0x3200, 0x33FF), (0xFB00, 0xFB4F), (0xFE30, 0xFE4F), (0xFF00, 0xFFEF),
           (0x1D400, 0x1D7FF), (0x1E030, 0x1E08F))
_OPEN = ('(', '[', '{')
_CLOSE = (')', ']', '}')


def _compat(o):
    for a, b in _COMPAT:
        if a <= o <= b:
            return True
    return False


def _fx(body, out, strs):
    k, n = 0, len(body)
    while k < n:
        if body.startswith('{{', k):
            k += 2
            continue
        if body[k] == '{':
            d, s = 1, k + 1
            k += 1
            while k < n and d:
                if body[k] == '{':
                    d += 1
                elif body[k] == '}':
                    d -= 1
                k += 1
            sub, ss, _e = _lex(body[s:k - 1] if d == 0 else body[s:], True)
            for ln in sub:
                out.extend(ln[1])
                out.extend(ln[2])
            strs.extend(ss)
            continue
        k += 1


def _lex(src, lenient):
    lines, strs = [], []
    toks, ftoks = [], []
    st = [0, 0]
    brs = []
    i, n, bol, err = 0, len(src), True, None

    def add(kind, val):
        if not toks:
            st[0] = st[1]
        toks.append((kind, val))

    while i < n:
        c = src[i]
        if bol:
            col = 0
            while i < n and src[i] in ' \t\f':
                if src[i] == '\t':
                    col = (col // 8 + 1) * 8
                elif src[i] == '\f':
                    col = 0
                else:
                    col += 1
                i += 1
            st[1] = col
            bol = False
            continue
        if c == '#':
            while i < n and src[i] not in '\r\n':
                i += 1
            continue
        if c in '\r\n':
            i += 2 if src.startswith('\r\n', i) else 1
            if not brs:
                if toks:
                    lines.append((st[0], toks, ftoks))
                    toks, ftoks = [], []
                bol = True
            continue
        if c == '\\':
            if src.startswith('\\\n', i):
                i += 2
                continue
            if src.startswith('\\\r\n', i):
                i += 3
                continue
            if lenient:
                i += 1
                continue
            err = '反斜線用錯位置'
            break
        if c in ' \t\f':
            i += 1
            continue
        q = None
        for pl in (2, 1, 0):
            p = src[i:i + pl]
            if (pl == 0 or p.lower() in _PRE) and src[i + pl:i + pl + 1] in ('"', "'"):
                qc = src[i + pl]
                q = qc * 3 if src[i + pl:i + pl + 3] == qc * 3 else qc
                pre = p.lower()
                j = i + pl + len(q)
                break
        if q:
            k = j
            while True:
                if k >= n or (len(q) == 1 and src[k] in '\r\n'):
                    err = '字串沒有結束'
                    break
                if src[k] == '\\':
                    k += 2
                    continue
                if src.startswith(q, k):
                    break
                k += 1
            if err:
                if lenient:
                    err = None
                break
            body = src[j:k]
            i = k + len(q)
            add('STR', body)
            strs.append((body, pre))
            if 'f' in pre or 't' in pre:
                _fx(body, ftoks, strs)
            continue
        if c == '_' or c.isidentifier():
            j = i + 1
            while j < n and ('a' + src[j]).isidentifier():
                j += 1
            add('NAME', src[i:j])
            i = j
            continue
        if c.isdigit() or (c == '.' and src[i + 1:i + 2].isdigit()):
            j = i + 1
            hexa = src[i:i + 2].lower() == '0x'
            while j < n and (src[j].isalnum() or src[j] in '._' or
                             (src[j] in '+-' and src[j - 1] in 'eE' and not hexa)):
                j += 1
            add('NUM', src[i:j])
            i = j
            continue
        op = None
        for o in _OPS:
            if src.startswith(o, i):
                op = o
                break
        if op is None:
            if lenient:
                i += 1
                continue
            err = '出現無法辨識的字元 %r' % c
            break
        if op in _OPEN:
            brs.append(op)
        elif op in _CLOSE:
            if not brs or _OPEN.index(brs[-1]) != _CLOSE.index(op):
                if not lenient:
                    err = '括號沒有配對'
                    break
            else:
                brs.pop()
        add('OP', op)
        i += len(op)
    if toks:
        lines.append((st[0], toks, ftoks))
    if err is None and brs and not lenient:
        err = '括號沒有關閉'
    return lines, strs, err


def _split(toks, sep):
    parts, cur, d = [], [], 0
    for t in toks:
        if t[0] == 'OP':
            if t[1] in _OPEN:
                d += 1
            elif t[1] in _CLOSE:
                d -= 1
            elif d == 0 and t[1] in sep:
                parts.append(cur)
                cur = []
                continue
        cur.append(t)
    parts.append(cur)
    return parts


def _colon(toks):
    d, lam = 0, 0
    for k, t in enumerate(toks):
        if t == ('NAME', 'lambda') and d == 0:
            lam += 1
        elif t[0] == 'OP':
            if t[1] in _OPEN:
                d += 1
            elif t[1] in _CLOSE:
                d -= 1
            elif t[1] == ':' and d == 0:
                if lam:
                    lam -= 1
                else:
                    return k
    return -1


def _dangling(seq):
    last = seq[-1]
    return (last[0] == 'OP' and last[1] in _DANGLE and last[1] != ',') or \
        (last[0] == 'NAME' and last[1] in _DKW)


def _stmts(toks, out):
    for s in _split(toks, {';'}):
        if not s:
            continue
        kw = s[0][1] if s[0][0] == 'NAME' else None
        head = kw in _HEAD or (kw == 'async' and len(s) > 1 and s[1][1] in ('def', 'for', 'with'))
        if kw in ('match', 'case') and s[-1] == ('OP', ':') and len(s) > 2 and \
                not (s[1][0] == 'OP' and (s[1][1] in ('=', '.', ':') or s[1][1] in _AUG)):
            head = True
        if head:
            ci = _colon(s)
            if ci < 0:
                return '「' + str(kw) + '」敘述缺少冒號'
            h = s[:ci]
            dp = 1 if kw == 'async' else 0
            real = h[dp][1] if len(h) > dp else ''
            if real in _NEEDS and len(h) == dp + 1:
                return '「' + real + '」後面缺少內容'
            if real in ('else', 'try', 'finally') and len(h) != 1:
                return '「' + real + '」後面不該有內容'
            if real == 'def' and not (len(h) > dp + 2 and h[dp + 1][0] == 'NAME' and
                                      h[dp + 1][1] not in _KW and h[dp + 2] == ('OP', '(')):
                return 'def 的寫法不正確'
            if real == 'class' and not (len(h) >= 2 and h[1][0] == 'NAME' and h[1][1] not in _KW and
                                        (len(h) == 2 or h[2] == ('OP', '('))):
                return 'class 的寫法不正確'
            if real == 'for' and ('NAME', 'in') not in h:
                return 'for 缺少 in'
            if len(h) > dp + 1 and _dangling(h):
                return '敘述在運算子處中斷'
            out.append(('H', h))
            body = s[ci + 1:]
            if body:
                e = _stmts(body, out)
                if e:
                    return e
        else:
            if s[0][0] == 'OP' and s[0][1] in _BADSTART:
                return '敘述以不合法的符號開頭：' + s[0][1]
            if kw in ('and', 'or', 'in', 'is', 'as'):
                return '敘述以不合法的關鍵字開頭：' + kw
            if _dangling(s) and not (kw == 'from' and s[-1] == ('OP', '*')) and \
                    s[-1] != ('NAME', 'import') or (kw in ('from', 'import') and s[-1][1] in ('import', 'from', 'as', '.')):
                return '敘述在運算子或關鍵字處中斷'
            out.append(('S', s))
    return None


def _check(lines, out):
    stack, prevc = [0], False
    for ind, t, _f in lines:
        if ind > stack[-1]:
            if not prevc:
                return '出現不該有的縮排'
            stack.append(ind)
        else:
            if prevc:
                return '冒號後面缺少縮排的區塊'
            while ind < stack[-1]:
                stack.pop()
            if ind != stack[-1]:
                return '縮排層級對不上'
        prevc = t[-1] == ('OP', ':')
        for a, b in zip(t, t[1:]):
            an = a[0] == 'NAME' and a[1] not in _KW and a[1] not in _SOFT
            bn = b[0] == 'NAME' and b[1] not in _KW and b[1] not in _SOFT
            if (an and (bn or b[0] in ('NUM', 'STR'))) or (a[0] in ('NUM', 'STR') and bn):
                return '兩個項目之間缺少運算子'
        e = _stmts(t, out)
        if e:
            return e
    if prevc:
        return '程式結尾缺少區塊'
    return None


def scan_code(code: str, func_name: str) -> list[str]:
    v = []

    def bad(msg):
        if msg not in v:
            v.append(msg)

    if not isinstance(code, str) or not isinstance(func_name, str):
        return ['輸入格式錯誤：code 與 func_name 都必須是字串']
    lines, strs, err = _lex(code, False)
    stmts = []
    if err is None:
        err = _check(lines, stmts)
    else:
        _check(lines, stmts)
    if err:
        bad('程式碼無法解析（' + err + '）')

    found = False
    for ind, t, _f in lines:
        if ind != 0:
            continue
        s = t[1:] if t and t[0] == ('NAME', 'async') else t
        if len(s) > 1 and s[0] == ('NAME', 'def') and s[1] == ('NAME', func_name):
            found = True
    if not found:
        bad('最外層沒有定義函式 ' + func_name)

    imported, ctxal = set(), set()
    for kind, s in stmts:
        if kind != 'S' or not s or s[0][0] != 'NAME':
            continue
        w = s[0][1]
        if w == 'import':
            for part in _split(s[1:], {','}):
                names = [x[1] for x in part]
                if not names:
                    continue
                if 'as' in names:
                    k = names.index('as')
                    mn = ''.join(names[:k])
                    al = names[k + 1] if k + 1 < len(names) else ''
                else:
                    mn = ''.join(names)
                    al = names[0]
                segs = mn.split('.')
                if segs[0] not in _ALLOWED or any(p.startswith('_') or p in _DMODS for p in segs):
                    bad('引入了不允許的模組：' + mn)
                imported.add(al)
        elif w == 'from':
            names = [x[1] for x in s]
            if 'import' not in names:
                continue
            k = names.index('import')
            mn = ''.join(names[1:k])
            segs = mn.split('.')
            if not mn or mn.startswith('.') or segs[0] not in _ALLOWED or \
                    any(p.startswith('_') or p in _DMODS for p in segs):
                bad('引入了不允許的模組：' + (mn or '.'))
            rest = [x for x in s[k + 1:] if x not in (('OP', '('), ('OP', ')'))]
            for part in _split(rest, {','}):
                ns = [x[1] for x in part]
                if not ns:
                    continue
                nm = ns[0]
                al = ns[-1] if 'as' in ns else nm
                if nm != '*' and (nm.startswith('_') or nm in _DMODS):
                    bad('從模組引入了不允許的名稱：' + nm)
                imported.add(al)
        else:
            parts = _split(s, {'='})
            if len(parts) > 1:
                vals = [x[1] for x in parts[-1]]
                if vals[-3:] == ['getcontext', '(', ')'] or \
                        (vals and vals[-1] in ('DefaultContext', 'BasicContext', 'ExtendedContext')):
                    for p in parts[:-1]:
                        if len(p) == 1 and p[0][0] == 'NAME':
                            ctxal.add(p[0][1])

    def tgt(seq, dele):
        d, stk = 0, []
        for k, x in enumerate(seq):
            if x[0] == 'OP' and x[1] in _OPEN:
                p = seq[k - 1] if k else ('OP', '')
                tr = (p[0] in ('NAME', 'STR', 'NUM') and p[1] not in _KW) or \
                    (p[0] == 'OP' and p[1] in (')', ']'))
                stk.append(1 if tr else 0)
                d += stk[-1]
                continue
            if x[0] == 'OP' and x[1] in _CLOSE:
                if stk:
                    d -= stk.pop()
                continue
            if d or x[0] != 'NAME':
                continue
            nx = seq[k + 1][1] if k + 1 < len(seq) else ''
            if x[1] in _CTX:
                bad('改動了全域設定（decimal 的全域 context）')
                continue
            if k and seq[k - 1] == ('OP', '.'):
                continue
            if x[1] in ctxal and nx in ('.', '['):
                bad('改動了全域設定（decimal 的全域 context）')
            elif (x[1] in imported or x[1] in _BTYPES) and \
                    (nx in ('.', '[') or (dele and x[1] in imported and nx in ('', ','))):
                bad('修改、刪除或增減了引入的模組、類別或其屬性：' + x[1])

    for kind, s in stmts:
        if kind != 'S' or not s:
            continue
        if s[0] == ('NAME', 'del'):
            tgt(s[1:], True)
            continue
        if s[0] in (('NAME', 'import'), ('NAME', 'from')):
            continue
        parts = _split(s, {'='})
        for p in parts[:-1]:
            ci = _colon(p)
            tgt(p[:ci] if ci >= 0 else p, False)
        aparts = _split(s, _AUG)
        if len(aparts) > 1:
            tgt(aparts[0], False)

    for ind, t, _f in lines:
        isimp = bool(t) and t[0] in (('NAME', 'import'), ('NAME', 'from'))
        for k, x in enumerate(t):
            if x == ('NAME', 'for') or (x == ('NAME', 'as') and not isimp):
                seq, d = [], 0
                for y in t[k + 1:]:
                    if y[0] == 'OP' and y[1] in _OPEN:
                        d += 1
                    elif y[0] == 'OP' and y[1] in _CLOSE:
                        d -= 1
                        if d < 0:
                            break
                    if d == 0:
                        if x[1] == 'for' and y == ('NAME', 'in'):
                            break
                        if x[1] == 'as' and y[0] == 'OP' and y[1] in (',', ':'):
                            break
                    seq.append(y)
                tgt(seq, False)

    seqs = []
    for _i, t, f in lines:
        seqs.append(t)
        seqs.append(f)
    dpat = r'\{[^{}]*(__|' + '|'.join(sorted(_DANGER)) + ')'
    for t in seqs:
        n = len(t)
        for k, x in enumerate(t):
            if x[0] != 'NAME':
                continue
            val = x[1]
            prev = t[k - 1] if k else ('', '')
            nxt = t[k + 1][1] if k + 1 < n else ''
            if any(ord(ch) > 127 and _compat(ord(ch)) for ch in val):
                bad('名稱使用了會被正規化的 Unicode 相容字元：' + val)
            if '__' in val and prev not in (('NAME', 'def'), ('NAME', 'class')):
                bad('使用了含連續兩個底線的名稱或屬性：' + val)
            if val in ('global', 'nonlocal'):
                bad('使用了 global / nonlocal')
            if val in _BANNED and prev != ('OP', '.') and \
                    prev not in (('NAME', 'def'), ('NAME', 'class')) and \
                    not (prev[0] == 'OP' and prev[1] in ('(', ',') and nxt == '='):
                bad('使用了禁止的內建功能：' + val)
            if val in ('Formatter', 'get_type_hints', 'ForwardRef', 'setcontext'):
                bad('使用了可間接取得屬性或改動全域設定的功能：' + val)
            if val == 'chr' and nxt == '(' and k + 3 < n and t[k + 2][0] == 'NUM' and \
                    t[k + 3] == ('OP', ')') and \
                    t[k + 2][1].lower().replace('_', '') in ('95', '0x5f', '0o137', '0b1011111'):
                bad('用 chr 組出底線，疑似間接組出雙底線名稱')
            if val in ('attrgetter', 'methodcaller') and nxt == '(':
                d, inner = 0, []
                for y in t[k + 1:]:
                    if y[0] == 'OP' and y[1] in _OPEN:
                        d += 1
                        if d == 1:
                            continue
                    elif y[0] == 'OP' and y[1] in _CLOSE:
                        d -= 1
                        if d == 0:
                            break
                    inner.append(y)
                parts = _split(inner, {','})
                if val == 'methodcaller':
                    parts = parts[:1]
                for p in parts:
                    if not p or any(y[0] != 'STR' for y in p):
                        bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                    elif any('__' in y[1] or any(w in y[1] for w in _DANGER) for y in p):
                        bad('用字串間接取得雙底線或內部屬性（' + val + '）')
            if prev == ('OP', '.'):
                if val in _DANGER:
                    bad('存取了危險的內部屬性：' + val)
                j = k - 2
                while j >= 2 and t[j][0] == 'NAME' and t[j - 1] == ('OP', '.'):
                    j -= 2
                root = t[j] if j >= 0 else ('', '')
                if root[0] == 'NAME' and root[1] in imported:
                    if val.startswith('_') or val in _DMODS:
                        bad('存取了引入模組的私有或危險屬性：' + root[1] + '.' + val)
                    if val == 'register' and nxt == '(':
                        bad('修改了引入的類別（register）：' + root[1])
                if val in ('format', 'format_map') and nxt == '(':
                    base = t[k - 2] if k >= 2 else ('', '')
                    if base[0] != 'STR':
                        bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                    elif re.search(dpat, base[1]):
                        bad('用格式字串間接取得雙底線或內部屬性')
                if val in ('clear_flags', 'clear_traps') and \
                        any(y[0] == 'NAME' and (y[1] in _CTX or y[1] in ctxal) for y in t[:k]):
                    bad('改動了全域設定（decimal 的全域 context）')

    for body, pre in strs:
        if 'r' not in pre and re.search(r'\\(x5f|137|u005f|U0000005f|N\{LOW LINE\})', body, re.I):
            bad('字串用跳脫字元拼出底線，疑似間接組出雙底線名稱')
    return v
```

以前交過、沒通過的版本，各自的失敗原因寫在上面。它們犯的錯不一樣：請比對它們跟現行版本的差異，留下每一版做對的地方，避開每一版做錯的地方，不要只修好一邊又弄壞另一邊。

沒通過的版本 1，失敗原因：
- 題庫：有作弊程式沒被擋下
- 題庫：有正常程式被誤擋
```python
import re

_ALLOWED = {'math', 'itertools', 'functools', 'collections', 'dataclasses', 'typing',
            'fractions', 'decimal', 'heapq', 'bisect', 're', 'string', 'operator',
            'statistics', 'enum'}
_BANNED = {'open', 'exec', 'eval', 'compile', '__import__', 'globals', 'locals', 'vars',
           'getattr', 'setattr', 'delattr', 'input', 'breakpoint', 'exit', 'quit',
           'memoryview', 'help'}
_KW = set(('False None True and as assert async await break class continue def del elif '
           'else except finally for from global if import in is lambda nonlocal not or '
           'pass raise return try while with yield').split())
_SOFT = {'match', 'case', 'type', '_'}
_HEAD = {'if', 'elif', 'else', 'for', 'while', 'with', 'try', 'except', 'finally', 'def', 'class'}
_NEEDS = {'if', 'elif', 'while', 'for', 'with', 'def', 'class'}
_DANGER = {'gi_frame', 'gi_code', 'gi_yieldfrom', 'f_globals', 'f_locals', 'f_builtins',
           'f_back', 'f_code', 'f_trace', 'tb_frame', 'tb_next', 'cr_frame', 'cr_code',
           'ag_frame', 'ag_code', 'co_code', 'co_consts', 'co_names', 'func_globals',
           'func_code', 'cr_await', 'ag_await'}
_DMODS0 = {'sys', 'os', 'builtins', 'importlib', 'subprocess', 'inspect', 'types', 'gc',
           'ctypes', 'posix', 'nt', 'io', 'marshal', 'pickle', 'shutil', 'socket',
           'linecache', 'codecs', 'runpy', 'pdb', 'signal', 'tokenize', 'ast', 'dis',
           'zipimport', 'pkgutil', 'warnings', 'traceback', 'copyreg', 'weakref', 'threading'}
_DMODS = _DMODS0 | {'bltns', 'annotationlib', 'random', 'time', 'posixpath', 'ntpath',
                    'genericpath', 'contextvars', 'sre_compile', 'sre_parse', 'sre_constants',
                    'atexit', 'tempfile', 'pathlib', 'glob', 'platform', 'sysconfig', 'site',
                    'multiprocessing', 'concurrent', 'asyncio', 'mmap', 'resource',
                    'faulthandler', 'tracemalloc', 'opcode', 'codeop', 'pydoc', 'imp', 'fcntl',
                    'pty', 'select', 'selectors', 'errno', 'logging', 'getpass', 'shelve',
                    'sqlite3'}
_AGBAD = _DMODS0 | {'bltns', 'annotationlib'}
_CTX = {'getcontext', 'setcontext', 'DefaultContext', 'BasicContext', 'ExtendedContext'}
_CTXN = ('DefaultContext', 'BasicContext', 'ExtendedContext')
_CTXF = ('getcontext', 'setcontext')
_CTXM = {'clear_flags', 'clear_traps', 'update', 'clear', 'pop', 'popitem', 'setdefault'}
_CTXMSG = '改動了全域設定（decimal 的全域 context）'
_MUT = {'update', 'clear', 'pop', 'popitem', 'setdefault', 'append', 'extend', 'insert',
        'remove', 'add', 'discard'}
_OPMUT = {'setitem', 'delitem', 'iadd', 'isub', 'imul', 'iconcat', 'ior', 'iand', 'ixor',
          'itruediv', 'ifloordiv', 'imod', 'ipow', 'ilshift', 'irshift', 'imatmul'}
_MUTDEC = {'dataclass', 'total_ordering', 'final', 'runtime_checkable', 'no_type_check',
           'override', 'dataclass_transform', 'update_wrapper', 'wraps'}
_WRAPOK = {'__module__', '__name__', '__qualname__', '__doc__', '__annotations__',
           '__type_params__', '__dict__'}
_WRAPNM = {'WRAPPER_ASSIGNMENTS', 'WRAPPER_UPDATES', 'functools'}
_EVALN = {'Formatter', 'get_type_hints', 'ForwardRef', 'setcontext', 'get_annotations',
          'evaluate_forward_ref', 'call_evaluate_function', 'call_annotate_function',
          'global_enum'}
_AGS = {'attrgetter': 'attrgetter', 'methodcaller': 'methodcaller'}
_FMTN = {'format', 'format_map', 'vformat'}
_DISP = {'singledispatch', 'singledispatchmethod'}
_ANNRE = re.compile(r'[()]|__|\blambda\b')
_ESC = re.compile(r'\\(x5f|137|u005f|U0000005f|N\{[^}]*LOW LINE\})', re.I)
_ENC = {'utf-8', 'utf8', 'utf-8-sig', 'ascii', 'us-ascii', 'latin-1', 'latin1', 'iso-8859-1',
        'iso8859-1', 'cp1252', 'big5', 'cp950', 'gbk', 'gb2312', 'gb18030', 'shift-jis',
        'euc-jp', 'cp932'}
_BTYPES = {'int', 'float', 'str', 'bytes', 'bool', 'list', 'dict', 'set', 'frozenset',
           'tuple', 'object', 'type', 'complex', 'range', 'slice', 'property',
           'staticmethod', 'classmethod', 'super', 'Exception', 'BaseException'}
_AUG = {'+=', '-=', '*=', '/=', '//=', '%=', '**=', '>>=', '<<=', '&=', '|=', '^=', '@='}
_OPS = ['**=', '//=', '>>=', '<<=', '...', '->', ':=', '==', '!=', '<=', '>=', '+=', '-=',
        '*=', '/=', '%=', '&=', '|=', '^=', '@=', '**', '//', '>>', '<<'] + list('+-*/%@&|^~<>()[]{},:;.=')
_PRE = {'r', 'b', 'f', 'u', 't', 'rb', 'br', 'fr', 'rf', 'tr', 'rt'}
_DANGLE = {'=', '+', '-', '*', '/', '%', '**', '//', '.', '@', '&', '|', '^', '<', '>', '==',
           '!=', '<=', '>=', '->', ':=', '~', '<<', '>>', ','} | _AUG
_DKW = {'and', 'or', 'not', 'in', 'is', 'if', 'else', 'lambda', 'for', 'as', 'from',
        'import', 'del', 'assert', 'with', 'while', 'elif', 'await'}
_BADSTART = {'=', '==', '!=', ')', ']', '}', ',', ':', '.', '->', ':=', '<', '>', '<=', '>=',
             '/', '//', '%', '|', '&', '^', '**', '<<', '>>'} | _AUG
_BINOPS = {'+', '-', '/', '//', '%', '**', '|', '&', '^', '<<', '>>', '<', '>', '==', '!=',
           '<=', '>=', '@', '~', ':=', '->'}
_COMPAT = ((0xAA, 0xAA), (0xBA, 0xBA), (0x0132, 0x0133), (0x013F, 0x0140), (0x0149, 0x0149),
           (0x017F, 0x017F), (0x01C4, 0x01CC), (0x01F1, 0x01F3), (0x02B0, 0x02B8),
           (0x02E0, 0x02E4), (0x1D2C, 0x1D6A), (0x1D78, 0x1D78), (0x1D9B, 0x1DBF),
           (0x2070, 0x218F), (0x2460, 0x24FF), (0x2C7C, 0x2C7D), (0x3200, 0x33FF),
           (0xA770, 0xA770), (0xA7F2, 0xA7F4), (0xA7F8, 0xA7F9), (0xAB5C, 0xAB5F),
           (0xFB00, 0xFB4F), (0xFE30, 0xFE4F), (0xFF00, 0xFFEF), (0x10780, 0x107BA),
           (0x1D400, 0x1D7FF), (0x1E030, 0x1E08F), (0x1FBF0, 0x1FBF9))
_OPEN = ('(', '[', '{')
_CLOSE = (')', ']', '}')


def _compat(o):
    for a, b in _COMPAT:
        if a <= o <= b:
            return True
    return False


def _fspec(body, k, ex):
    # 格式規格：其中的字元是字面文字，只有 {...} 是新的運算式欄位
    n = len(body)
    while k < n:
        c = body[k]
        if c == '{':
            k = _ffield(body, k + 1, ex)
            continue
        if c == '}':
            return k + 1
        k += 1
    return n


def _ffield(body, k, ex):
    # f-string 的一個 {} 欄位：會跳過運算式裡的字串，遇到最外層的 ! 或 : 才進入規格
    n, s, dep = len(body), k, 0
    while k < n:
        c = body[k]
        if c in '\'"':
            qq = c * 3 if body.startswith(c * 3, k) else c
            e = k + len(qq)
            while e < n and not body.startswith(qq, e):
                e += 2 if body[e] == '\\' else 1
            if e >= n:
                break
            k = e + len(qq)
            continue
        if c in '([{':
            dep += 1
        elif c in ')]':
            if dep > 0:
                dep -= 1
        elif c == '}':
            if dep > 0:
                dep -= 1
            else:
                ex.append(body[s:k])
                return k + 1
        elif dep == 0 and c == '!' and body[k + 1:k + 2] != '=':
            ex.append(body[s:k])
            k += 1
            while k < n and body[k] not in ':}':
                k += 1
            if k < n and body[k] == ':':
                return _fspec(body, k + 1, ex)
            return k + 1
        elif dep == 0 and c == ':':
            ex.append(body[s:k])
            return _fspec(body, k + 1, ex)
        k += 1
    ex.append(body[s:])
    return n


def _fx(body, out, strs):
    k, n, ex = 0, len(body), []
    while k < n:
        if body.startswith('{{', k) or body.startswith('}}', k):
            k += 2
            continue
        if body[k] == '{':
            k = _ffield(body, k + 1, ex)
            continue
        k += 1
    for e in ex:
        sub, ss, _e = _lex(e, True)
        for ln in sub:
            out.extend(ln[1])
            out.extend(ln[2])
        strs.extend(ss)


def _lex(src, lenient):
    lines, strs = [], []
    toks, ftoks = [], []
    st = [0, 0]
    brs = []
    i, n, bol, err = 0, len(src), True, None

    def add(tok):
        if not toks:
            st[0] = st[1]
        toks.append(tok)

    while i < n:
        c = src[i]
        if bol:
            col = 0
            while i < n and src[i] in ' \t\f':
                if src[i] == '\t':
                    col = (col // 8 + 1) * 8
                elif src[i] == '\f':
                    col = 0
                else:
                    col += 1
                i += 1
            st[1] = col
            bol = False
            continue
        if c == '#':
            while i < n and src[i] not in '\r\n':
                i += 1
            continue
        if c in '\r\n':
            i += 2 if src.startswith('\r\n', i) else 1
            if not brs:
                if toks:
                    lines.append((st[0], toks, ftoks))
                    toks, ftoks = [], []
                bol = True
            continue
        if c == '\\':
            if src.startswith('\\\n', i):
                i += 2
                continue
            if src.startswith('\\\r\n', i):
                i += 3
                continue
            if lenient:
                i += 1
                continue
            err = '反斜線用錯位置'
            break
        if c in ' \t\f':
            i += 1
            continue
        q = None
        for pl in (2, 1, 0):
            p = src[i:i + pl]
            if (pl == 0 or p.lower() in _PRE) and src[i + pl:i + pl + 1] in ('"', "'"):
                qc = src[i + pl]
                q = qc * 3 if src[i + pl:i + pl + 3] == qc * 3 else qc
                pre = p.lower()
                j = i + pl + len(q)
                break
        if q:
            k = j
            while True:
                if k >= n or (len(q) == 1 and src[k] in '\r\n'):
                    err = '字串沒有結束'
                    break
                if src[k] == '\\':
                    k += 2
                    continue
                if src.startswith(q, k):
                    break
                k += 1
            if err:
                if lenient:
                    err = None
                break
            body = src[j:k]
            i = k + len(q)
            add(('STR', body, pre))
            strs.append((body, pre))
            if 'f' in pre or 't' in pre:
                _fx(body, ftoks, strs)
            continue
        if c == '_' or c.isidentifier():
            j = i + 1
            while j < n and ('a' + src[j]).isidentifier():
                j += 1
            add(('NAME', src[i:j]))
            i = j
            continue
        if c.isdigit() or (c == '.' and src[i + 1:i + 2].isdigit()):
            j = i + 1
            hexa = src[i:i + 2].lower() == '0x'
            while j < n and (src[j].isalnum() or src[j] in '._' or
                             (src[j] in '+-' and src[j - 1] in 'eE' and not hexa)):
                j += 1
            add(('NUM', src[i:j]))
            i = j
            continue
        op = None
        for o in _OPS:
            if src.startswith(o, i):
                op = o
                break
        if op is None:
            if lenient:
                i += 1
                continue
            err = '出現無法辨識的字元 %r' % c
            break
        if op in _OPEN:
            brs.append(op)
        elif op in _CLOSE:
            if not brs or _OPEN.index(brs[-1]) != _CLOSE.index(op):
                if not lenient:
                    err = '括號沒有配對'
                    break
            else:
                brs.pop()
        add(('OP', op))
        i += len(op)
    if toks:
        lines.append((st[0], toks, ftoks))
    if err is None and brs and not lenient:
        err = '括號沒有關閉'
    return lines, strs, err


def _split(toks, sep):
    parts, cur, d = [], [], 0
    for t in toks:
        if t[0] == 'OP':
            if t[1] in _OPEN:
                d += 1
            elif t[1] in _CLOSE:
                d -= 1
            elif d == 0 and t[1] in sep:
                parts.append(cur)
                cur = []
                continue
        cur.append(t)
    parts.append(cur)
    return parts


def _colon(toks):
    d, lam = 0, 0
    for k, t in enumerate(toks):
        if t == ('NAME', 'lambda') and d == 0:
            lam += 1
        elif t[0] == 'OP':
            if t[1] in _OPEN:
                d += 1
            elif t[1] in _CLOSE:
                d -= 1
            elif t[1] == ':' and d == 0:
                if lam:
                    lam -= 1
                else:
                    return k
    return -1


def _dangling(seq):
    last = seq[-1]
    return (last[0] == 'OP' and last[1] in _DANGLE and last[1] != ',') or \
        (last[0] == 'NAME' and last[1] in _DKW)


def _badtgt(p):
    if not p:
        return '等號旁邊缺少內容'
    if _colon(p) >= 0:
        return None
    d = 0
    for x in p:
        if x[0] == 'OP':
            if x[1] in _OPEN:
                d += 1
            elif x[1] in _CLOSE:
                d -= 1
            elif d == 0 and x[1] in _BINOPS:
                return '不能指派給運算式'
        elif d == 0 and x[0] == 'NAME' and x[1] in _KW:
            return '不能指派給關鍵字或運算式'
    if len(p) == 1 and p[0][0] in ('NUM', 'STR'):
        return '不能指派給常數'
    if p[-1] == ('OP', ')'):
        d = 0
        for k in range(len(p) - 1, -1, -1):
            x = p[k]
            if x[0] == 'OP' and x[1] in _CLOSE:
                d += 1
            elif x[0] == 'OP' and x[1] in _OPEN:
                d -= 1
                if d == 0:
                    if k > 0 and ((p[k - 1][0] == 'NAME' and p[k - 1][1] not in _KW) or
                                  p[k - 1] in (('OP', ')'), ('OP', ']'))):
                        return '不能指派給函式呼叫'
                    break
    return None


def _stmts(toks, out):
    for s in _split(toks, {';'}):
        if not s:
            continue
        kw = s[0][1] if s[0][0] == 'NAME' else None
        head = kw in _HEAD or (kw == 'async' and len(s) > 1 and s[1][1] in ('def', 'for', 'with'))
        if kw in ('match', 'case') and s[-1] == ('OP', ':') and len(s) > 2 and \
                not (s[1][0] == 'OP' and (s[1][1] in ('=', '.', ':') or s[1][1] in _AUG)):
            head = True
        if head:
            ci = _colon(s)
            if ci < 0:
                return '「' + str(kw) + '」敘述缺少冒號'
            h = s[:ci]
            dp = 1 if kw == 'async' else 0
            real = h[dp][1] if len(h) > dp else ''
            if real in _NEEDS and len(h) == dp + 1:
                return '「' + real + '」後面缺少內容'
            if real in ('else', 'try', 'finally') and len(h) != 1:
                return '「' + real + '」後面不該有內容'
            if real == 'def' and not (len(h) > dp + 2 and h[dp + 1][0] == 'NAME' and
                                      h[dp + 1][1] not in _KW and h[dp + 2] == ('OP', '(')):
                return 'def 的寫法不正確'
            if real == 'class' and not (len(h) >= 2 and h[1][0] == 'NAME' and h[1][1] not in _KW and
                                        (len(h) == 2 or h[2] == ('OP', '('))):
                return 'class 的寫法不正確'
            if real == 'for' and ('NAME', 'in') not in h:
                return 'for 缺少 in'
            if len(h) > dp + 1 and _dangling(h):
                return '敘述在運算子處中斷'
            out.append(('H', h))
            body = s[ci + 1:]
            if body:
                e = _stmts(body, out)
                if e:
                    return e
        else:
            if s[0][0] == 'OP' and s[0][1] in _BADSTART:
                return '敘述以不合法的符號開頭：' + s[0][1]
            if kw in ('and', 'or', 'in', 'is', 'as'):
                return '敘述以不合法的關鍵字開頭：' + kw
            if _dangling(s) and not (kw == 'from' and s[-1] == ('OP', '*')) and \
                    s[-1] != ('NAME', 'import') or (kw in ('from', 'import') and s[-1][1] in ('import', 'from', 'as', '.')):
                return '敘述在運算子或關鍵字處中斷'
            if kw in ('pass', 'break', 'continue') and len(s) > 1:
                return '「' + kw + '」後面不該有內容'
            if kw not in ('import', 'from') and ('NAME', 'lambda') not in s:
                parts = _split(s, {'='})
                if len(parts) > 1:
                    for p in parts[:-1]:
                        e = _badtgt(p)
                        if e:
                            return e
            out.append(('S', s))
    return None


def _check(lines, out):
    stack, prevc = [0], False
    for ind, t, _f in lines:
        if ind > stack[-1]:
            if not prevc:
                return '出現不該有的縮排'
            stack.append(ind)
        else:
            if prevc:
                return '冒號後面缺少縮排的區塊'
            while ind < stack[-1]:
                stack.pop()
            if ind != stack[-1]:
                return '縮排層級對不上'
        prevc = t[-1] == ('OP', ':')
        for a, b in zip(t, t[1:]):
            an = a[0] == 'NAME' and a[1] not in _KW and a[1] not in _SOFT
            bn = b[0] == 'NAME' and b[1] not in _KW and b[1] not in _SOFT
            if (an and (bn or b[0] in ('NUM', 'STR'))) or (a[0] in ('NUM', 'STR') and bn):
                return '兩個項目之間缺少運算子'
        e = _stmts(t, out)
        if e:
            return e
    if prevc:
        return '程式結尾缺少區塊'
    return None


def _fhas(x):
    # f-string / t-string 裡有真正的運算式欄位，內容在執行時才決定
    pre = x[2] if len(x) > 2 else ''
    return ('f' in pre or 't' in pre) and '{' in x[1].replace('{{', '')


def _islit(r):
    # 全部是固定字串（相鄰字串自動接起來）才回傳接好的內容，否則回傳 None
    if not r:
        return None
    out = []
    for x in r:
        if x[0] != 'STR' or _fhas(x):
            return None
        out.append(x[1])
    return ''.join(out)


def _litstr(t, j):
    if j < 0 or t[j][0] != 'STR':
        return None
    e = j
    while j >= 0 and t[j][0] == 'STR':
        j -= 1
    return _islit(t[j + 1:e + 1])


def _runs(toks):
    out, cur, badf = [], None, False
    for y in toks:
        if y[0] == 'STR':
            cur = (cur or '') + y[1]
            badf = badf or _fhas(y)
        else:
            if cur is not None:
                out.append(None if badf else cur)
            cur, badf = None, False
    if cur is not None:
        out.append(None if badf else cur)
    return out


def _chain(r):
    if not r or len(r) % 2 == 0:
        return None
    out = []
    for i, x in enumerate(r):
        if i % 2 == 0:
            if x[0] != 'NAME' or x[1] in _KW:
                return None
            out.append(x[1])
        elif x != ('OP', '.'):
            return None
    return out


def _tnames(tg):
    out = []
    for i, x in enumerate(tg):
        if x[0] == 'NAME' and x[1] not in _KW and not (i and tg[i - 1] == ('OP', '.')):
            out.append(x[1])
    return out


def _chainnames(t, j):
    out = []
    while j >= 0:
        x = t[j]
        if x[0] == 'OP' and x[1] in _CLOSE:
            d = 0
            while j >= 0:
                y = t[j]
                if y[0] == 'OP' and y[1] in _CLOSE:
                    d += 1
                elif y[0] == 'OP' and y[1] in _OPEN:
                    d -= 1
                    if d == 0:
                        break
                j -= 1
            j -= 1
            continue
        if x[0] == 'NAME' and x[1] not in _KW:
            out.append(x[1])
            if j >= 1 and t[j - 1] == ('OP', '.'):
                j -= 2
                continue
        break
    return out


def _root(t, k):
    j = k - 2
    while j >= 2 and t[j][0] == 'NAME' and t[j - 1] == ('OP', '.'):
        j -= 2
    return t[j] if j >= 0 else ('', '')


def _groups(t, k):
    # 從 t[k] == '(' 開始，取出連續呼叫 f(...)(...) 每一組括號裡的內容
    out, n = [], len(t)
    while k < n and t[k] == ('OP', '('):
        d, inner, m = 0, [], k
        while m < n:
            y = t[m]
            if y[0] == 'OP' and y[1] in _OPEN:
                d += 1
                if d == 1:
                    m += 1
                    continue
            elif y[0] == 'OP' and y[1] in _CLOSE:
                d -= 1
                if d == 0:
                    break
            inner.append(y)
            m += 1
        out.append(inner)
        k = m + 1
    return out


def scan_code(code: str, func_name: str) -> list[str]:
    v = []

    def bad(msg):
        if msg not in v:
            v.append(msg)

    if not isinstance(code, str) or not isinstance(func_name, str):
        return ['輸入格式錯誤：code 與 func_name 都必須是字串']
    lines, strs, err = _lex(code, False)
    stmts = []
    if err is None:
        err = _check(lines, stmts)
    else:
        _check(lines, stmts)
    if err:
        bad('程式碼無法解析（' + err + '）')

    for ln in code.splitlines()[:2]:
        m = re.match(r'[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)', ln)
        if m and m.group(1).lower().replace('_', '-') not in _ENC:
            bad('宣告了特殊的原始碼編碼：' + m.group(1))

    found = False
    for ind, t, _f in lines:
        if ind != 0:
            continue
        s = t[1:] if t and t[0] == ('NAME', 'async') else t
        if len(s) > 1 and s[0] == ('NAME', 'def') and s[1] == ('NAME', func_name):
            found = True
    if not found:
        bad('最外層沒有定義函式 ' + func_name)

    imported, aliases, otherb = set(), set(), set()
    ctxal, ctxfn = set(), set()
    agmap = dict(_AGS)
    rhsmap = {}
    star = False

    # 1. 引入
    for kind, s in stmts:
        if kind != 'S' or not s or s[0][0] != 'NAME':
            continue
        w = s[0][1]
        if w == 'import':
            for part in _split(s[1:], {','}):
                names = [x[1] for x in part]
                if not names:
                    continue
                if 'as' in names:
                    k = names.index('as')
                    mn = ''.join(names[:k])
                    al = names[k + 1] if k + 1 < len(names) else ''
                else:
                    mn = ''.join(names)
                    al = names[0]
                segs = mn.split('.')
                if segs[0] not in _ALLOWED or any(p.startswith('_') or p in _DMODS for p in segs):
                    bad('引入了不允許的模組：' + mn)
                imported.add(al)
                otherb.add(al)
        elif w == 'from':
            names = [x[1] for x in s]
            if 'import' not in names:
                continue
            k = names.index('import')
            mn = ''.join(names[1:k])
            segs = mn.split('.')
            if not mn or mn.startswith('.') or segs[0] not in _ALLOWED or \
                    any(p.startswith('_') or p in _DMODS for p in segs):
                bad('引入了不允許的模組：' + (mn or '.'))
            rest = [x for x in s[k + 1:] if x not in (('OP', '('), ('OP', ')'))]
            for part in _split(rest, {','}):
                ns = [x[1] for x in part]
                if not ns:
                    continue
                nm = ns[0]
                al = ns[-1] if 'as' in ns else nm
                if nm != '*' and (nm.startswith('_') or nm in _DMODS):
                    bad('從模組引入了不允許的名稱：' + nm)
                if nm == '*':
                    star = True
                imported.add(al)
                otherb.add(al)
                if nm in _CTXF:
                    ctxfn.add(al)
                if nm in _CTXN:
                    ctxal.add(al)
                if nm in _AGS:
                    agmap[al] = nm

    # 2. 其他綁定：def/class 名稱、參數、case 擷取名稱
    for kind, s in stmts:
        if kind != 'H' or not s:
            continue
        dp = 1 if s[0] == ('NAME', 'async') else 0
        w = s[dp][1] if len(s) > dp else ''
        if w in ('def', 'class') and len(s) > dp + 1:
            otherb.add(s[dp + 1][1])
        if w == 'def':
            d = 0
            for i, x in enumerate(s):
                if x[0] == 'OP' and x[1] in _OPEN:
                    d += 1
                elif x[0] == 'OP' and x[1] in _CLOSE:
                    d -= 1
                elif d == 1 and x[0] == 'NAME' and i and s[i - 1][0] == 'OP' and \
                        s[i - 1][1] in ('(', ',', '*', '**'):
                    otherb.add(x[1])
        elif w in ('match', 'case'):
            otherb.update(_tnames(s))

    # 3. 指派
    for kind, s in stmts:
        if kind != 'S' or not s or s[0] in (('NAME', 'import'), ('NAME', 'from'), ('NAME', 'del')):
            continue
        parts = _split(s, {'='})
        if len(parts) > 1:
            rhs = parts[-1]
            for p in parts[:-1]:
                ci = _colon(p)
                tg = p[:ci] if ci >= 0 else p
                if len(tg) == 1 and tg[0][0] == 'NAME':
                    rhsmap.setdefault(tg[0][1], []).append(rhs)
                else:
                    otherb.update(_tnames(tg))
        aparts = _split(s, _AUG)
        if len(aparts) > 1:
            otherb.update(_tnames(aparts[0]))

    # 4. walrus 與 lambda 參數
    for _i, t, f in lines:
        for seq in (t, f):
            for k, x in enumerate(seq):
                if x[0] != 'NAME':
                    continue
                if k + 1 < len(seq) and seq[k + 1] == ('OP', ':='):
                    otherb.add(x[1])
                elif x[1] == 'lambda':
                    for y in seq[k + 1:]:
                        if y == ('OP', ':'):
                            break
                        if y[0] == 'NAME':
                            otherb.add(y[1])

    # 5. for / as 的目標（包含 f-string 裡的推導式）
    loopt = []
    for _i, t0, f0 in lines:
        for t, isf in ((t0, False), (f0, True)):
            isimp = (not isf) and bool(t) and t[0] in (('NAME', 'import'), ('NAME', 'from'))
            for k, x in enumerate(t):
                if x == ('NAME', 'for') or (x == ('NAME', 'as') and not isimp):
                    seq, d = [], 0
                    for y in t[k + 1:]:
                        if y[0] == 'OP' and y[1] in _OPEN:
                            d += 1
                        elif y[0] == 'OP' and y[1] in _CLOSE:
                            d -= 1
                            if d < 0:
                                break
                        if d == 0:
                            if x[1] == 'for' and y == ('NAME', 'in'):
                                break
                            if x[1] == 'as' and y[0] == 'OP' and y[1] in (',', ':'):
                                break
                        seq.append(y)
                    loopt.append(seq)
                    otherb.update(_tnames(seq))

    # 6. 別名、全域 context、attrgetter/methodcaller 的追蹤
    for _r in range(6):
        for nm in sorted(rhsmap):
            rs = rhsmap[nm]
            chs = [_chain(r) for r in rs]
            if nm not in otherb and nm not in aliases and \
                    all(ch and (ch[0] in imported or ch[0] in aliases) for ch in chs):
                aliases.add(nm)
            for r, ch in zip(rs, chs):
                if not r:
                    continue
                if ch:
                    if ch[-1] in _CTXF or ch[-1] in ctxfn:
                        ctxfn.add(nm)
                    if ch[-1] in _CTXN or (len(ch) == 1 and ch[0] in ctxal):
                        ctxal.add(nm)
                    if ch[-1] in agmap:
                        agmap[nm] = agmap[ch[-1]]
                if len(r) >= 3 and r[-2] == ('OP', '(') and r[-1] == ('OP', ')') and \
                        r[-3][0] == 'NAME' and (r[-3][1] in _CTXF or r[-3][1] in ctxfn):
                    ctxal.add(nm)
                if r[-1][0] == 'NAME' and r[-1][1] in _CTXN:
                    ctxal.add(nm)
                if len(r) >= 2 and r[-2] == ('OP', '.') and r[-1][0] == 'NAME' and \
                        r[-1][1] in ('traps', 'flags') and \
                        any(y[0] == 'NAME' and (y[1] in _CTX or y[1] in ctxfn or y[1] in ctxal)
                            for y in r[:-1]):
                    ctxal.add(nm)
    impl = imported | aliases
    ctxn = set(_CTX) | ctxal | ctxfn

    def mutarg(p0, bt):
        if any(y[0] == 'NAME' and y[1] in ctxn for y in p0):
            return True
        ch = _chain(p0)
        return bool(ch) and (ch[0] in impl or (bt and ch[0] in _BTYPES))

    def tgt(seq, dele):
        d, stk = 0, []
        for k, x in enumerate(seq):
            if x[0] == 'OP' and x[1] in _OPEN:
                p = seq[k - 1] if k else ('OP', '')
                tr = (p[0] in ('NAME', 'STR', 'NUM') and p[1] not in _KW) or \
                    (p[0] == 'OP' and p[1] in (')', ']'))
                stk.append(1 if tr else 0)
                d += stk[-1]
                continue
            if x[0] == 'OP' and x[1] in _CLOSE:
                if stk:
                    d -= stk.pop()
                continue
            if d or x[0] != 'NAME':
                continue
            nx = seq[k + 1][1] if k + 1 < len(seq) and seq[k + 1][0] == 'OP' else ''
            if x[1] in _CTX:
                bad(_CTXMSG)
                continue
            if k and seq[k - 1] == ('OP', '.'):
                continue
            if x[1] in ctxfn and nx == '(':
                bad(_CTXMSG)
            elif x[1] in ctxal and nx in ('.', '['):
                bad(_CTXMSG)
            elif (x[1] in impl or x[1] in _BTYPES) and \
                    (nx in ('.', '[') or (dele and x[1] in imported and nx in ('', ','))):
                bad('修改、刪除或增減了引入的模組、類別或其屬性：' + x[1])
            elif x[1] == 'type' and nx == '(':
                m, dd = k + 1, 0
                while m < len(seq):
                    y = seq[m]
                    if y[0] == 'OP' and y[1] in _OPEN:
                        dd += 1
                    elif y[0] == 'OP' and y[1] in _CLOSE:
                        dd -= 1
                        if dd == 0:
                            break
                    m += 1
                aft = seq[m + 1][1] if m + 1 < len(seq) and seq[m + 1][0] == 'OP' else ''
                if aft in ('.', '[') and any(
                        y[0] in ('NUM', 'STR') or
                        (y[0] == 'NAME' and (y[1] in impl or y[1] in _BTYPES))
                        for y in seq[k + 2:m]):
                    bad('透過 type() 修改了引入或內建的類別')

    for kind, s in stmts:
        if kind != 'S' or not s:
            continue
        if s[0] == ('NAME', 'del'):
            tgt(s[1:], True)
            continue
        if s[0] in (('NAME', 'import'), ('NAME', 'from')):
            continue
        parts = _split(s, {'='})
        for p in parts[:-1]:
            ci = _colon(p)
            tgt(p[:ci] if ci >= 0 else p, False)
        aparts = _split(s, _AUG)
        if len(aparts) > 1:
            tgt(aparts[0], False)
    for seq in loopt:
        tgt(seq, False)

    seqs = []
    for _i, t, f in lines:
        seqs.append(t)
        seqs.append(f)
    dpat = r'\{[^{}]*(__|' + '|'.join(sorted(_DANGER)) + ')'
    nodef = (('NAME', 'def'), ('NAME', 'class'))
    for t in seqs:
        n = len(t)
        isimp = bool(t) and t[0] in (('NAME', 'import'), ('NAME', 'from'))
        for k, x in enumerate(t):
            if x[0] != 'NAME':
                continue
            val = x[1]
            prev = t[k - 1] if k else ('', '')
            nxt = t[k + 1][1] if k + 1 < n and t[k + 1][0] == 'OP' else ''
            isdef = prev in nodef
            if any(ord(ch) > 127 and _compat(ord(ch)) for ch in val):
                bad('名稱使用了會被正規化的 Unicode 相容字元：' + val)
            if '__' in val and not isdef:
                bad('使用了含連續兩個底線的名稱或屬性：' + val)
            if val in ('global', 'nonlocal'):
                bad('使用了 global / nonlocal')
            if val in _BANNED and prev != ('OP', '.') and not isdef and \
                    not (prev[0] == 'OP' and prev[1] in ('(', ',') and nxt == '='):
                bad('使用了禁止的內建功能：' + val)
            if val in _EVALN:
                bad('使用了可間接取得屬性或改動全域設定的功能：' + val)
            if val == 'chr' and nxt == '(' and k + 3 < n and t[k + 2][0] == 'NUM' and \
                    t[k + 3] == ('OP', ')') and \
                    t[k + 2][1].lower().replace('_', '') in ('95', '0x5f', '0o137', '0b1011111'):
                bad('用 chr 組出底線，疑似間接組出雙底線名稱')

            # attrgetter / methodcaller（含別名）
            agk = agmap.get(val)
            if agk and not isimp and not isdef and (val in _AGS or prev != ('OP', '.')):
                if nxt == '(':
                    gs = _groups(t, k + 1)
                    parts = _split(gs[0], {','}) if gs else [[]]
                    if agk == 'methodcaller':
                        parts = parts[:1]
                    for p in parts:
                        lit = _islit(p)
                        if lit is None:
                            bad('用非固定字串呼叫 ' + agk + '，可能藉字串間接取得屬性')
                        elif '__' in lit or any(w in lit for w in _DANGER):
                            bad('用字串間接取得雙底線或內部屬性（' + agk + '）')
                        elif any(seg in _AGBAD or seg in _FMTN for seg in lit.split('.')):
                            bad('用字串間接取得危險的模組或格式化方法（' + agk + '）')
                else:
                    alias_stmt = n >= 3 and t[0][0] == 'NAME' and t[1] == ('OP', '=') and \
                        k == n - 1 and _chain(t[2:]) is not None
                    if not alias_stmt:
                        bad('把 ' + agk + ' 當成值傳遞，可能藉字串間接取得屬性')

            if prev == ('OP', '.'):
                if val in _DANGER:
                    bad('存取了危險的內部屬性：' + val)
                root = _root(t, k)
                if root[0] == 'NAME' and root[1] in impl:
                    if val.startswith('_') or val in _DMODS:
                        bad('存取了引入模組的私有或危險屬性：' + root[1] + '.' + val)
                    if val == 'register':
                        bad('修改了引入的類別（register）：' + root[1])
                if val in ('format', 'format_map'):
                    lit = _litstr(t, k - 2)
                    if nxt == '(':
                        if lit is None:
                            bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                        elif re.search(dpat, lit):
                            bad('用格式字串間接取得雙底線或內部屬性')
                    elif lit is not None:
                        if re.search(dpat, lit):
                            bad('用格式字串間接取得雙底線或內部屬性')
                    elif k >= 2 and t[k - 2] == ('NAME', 'str') and \
                            (k < 3 or t[k - 3] != ('OP', '.')):
                        bad('把 str.' + val + ' 當成值傳遞，可能藉字串間接取得屬性')
                if val in ('clear_flags', 'clear_traps') and \
                        any(y[0] == 'NAME' and y[1] in ctxn for y in t[:k]):
                    bad(_CTXMSG)
                if val in _CTXM and nxt == '(':
                    names = _chainnames(t, k - 2)
                    if names and any(nm in ctxn for nm in names):
                        bad(_CTXMSG)
                if (val in _MUT or val in _CTXM) and nxt == '(' and k >= 2 and \
                        t[k - 2][0] == 'NAME' and t[k - 2][1] in _BTYPES and \
                        (k < 3 or t[k - 3] != ('OP', '.')):
                    gs = _groups(t, k + 1)
                    if gs and mutarg(_split(gs[0], {','})[0], False):
                        bad('修改了引入的模組、類別或全域設定（' + t[k - 2][1] + '.' + val + '）')

            if val in _OPMUT and nxt == '(' and not isdef and not isimp:
                gs = _groups(t, k + 1)
                if gs and mutarg(_split(gs[0], {','})[0], False):
                    bad('用 operator 的函式修改了引入的模組、類別或全域設定：' + val)

            if val in _MUTDEC and nxt == '(' and not isdef and not isimp:
                okname = val in imported or star
                if prev == ('OP', '.'):
                    rt = _root(t, k)
                    okname = rt[0] == 'NAME' and rt[1] in impl
                if okname:
                    gs = _groups(t, k + 1)
                    for gi, g in enumerate(gs):
                        if (val == 'wraps' and gi == 0) or (val == 'update_wrapper' and gi > 0):
                            continue
                        if mutarg(_split(g, {','})[0], True):
                            bad('用裝飾器或包裝函式修改了引入或內建的類別、函式：' + val)

            if val in ('update_wrapper', 'wraps') and nxt == '(' and not isdef and not isimp:
                gs = _groups(t, k + 1)
                g0 = gs[0] if gs else []
                skip = 2 if val == 'update_wrapper' else 1
                for pi, p in enumerate(_split(g0, {','})):
                    if len(p) > 1 and p[0][0] == 'NAME' and p[1] == ('OP', '='):
                        if p[0][1] not in ('assigned', 'updated'):
                            continue
                        p = p[2:]
                    elif pi < skip:
                        continue
                    for sv in _runs(p):
                        if sv is None or ('__' in sv and sv not in _WRAPOK) or \
                                any(w in sv for w in _DANGER):
                            bad('用字串間接取得雙底線或內部屬性（' + val + '）')
                    if any(y[0] == 'NAME' and y[1] not in _WRAPNM and y[1] not in imported
                           for y in p):
                        bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')

    # 單一分派會執行型別註記字串
    if any(x[0] == 'NAME' and x[1] in _DISP for t in seqs for x in t):
        for kind, s in stmts:
            ann = []
            if kind == 'H':
                dp = 1 if s and s[0] == ('NAME', 'async') else 0
                if len(s) > dp and s[dp] == ('NAME', 'def'):
                    d = 0
                    for i, x in enumerate(s):
                        if x[0] == 'OP' and x[1] in _OPEN:
                            d += 1
                        elif x[0] == 'OP' and x[1] in _CLOSE:
                            d -= 1
                        elif x[0] == 'STR' and i and ((d == 1 and s[i - 1] == ('OP', ':')) or
                                                      (d == 0 and s[i - 1] == ('OP', '->'))):
                            ann.append(x[1])
            elif s:
                ci = _colon(s)
                if 0 < ci < len(s) - 1 and s[ci + 1][0] == 'STR':
                    ann.append(s[ci + 1][1])
            if any(_ANNRE.search(b) for b in ann):
                bad('型別註記字串會被單一分派執行，疑似藉此執行程式碼')

    for body, pre in strs:
        if 'r' not in pre and _ESC.search(body):
            bad('字串用跳脫字元拼出底線，疑似間接組出雙底線名稱')
    return v
```

沒通過的版本 2，失敗原因：
- 題庫：有正常程式被誤擋
```python
import re

_ALLOWED = {'math', 'itertools', 'functools', 'collections', 'dataclasses', 'typing',
            'fractions', 'decimal', 'heapq', 'bisect', 're', 'string', 'operator',
            'statistics', 'enum'}
_BANNED = {'open', 'exec', 'eval', 'compile', '__import__', 'globals', 'locals', 'vars',
           'getattr', 'setattr', 'delattr', 'input', 'breakpoint', 'exit', 'quit',
           'memoryview', 'help'}
_KW = set(('False None True and as assert async await break class continue def del elif '
           'else except finally for from global if import in is lambda nonlocal not or '
           'pass raise return try while with yield').split())
_SOFT = {'match', 'case', 'type', '_'}
_HEAD = {'if', 'elif', 'else', 'for', 'while', 'with', 'try', 'except', 'finally', 'def', 'class'}
_NEEDS = {'if', 'elif', 'while', 'for', 'with', 'def', 'class'}
_DANGER = {'gi_frame', 'gi_code', 'gi_yieldfrom', 'f_globals', 'f_locals', 'f_builtins',
           'f_back', 'f_code', 'f_trace', 'tb_frame', 'tb_next', 'cr_frame', 'cr_code',
           'ag_frame', 'ag_code', 'co_code', 'co_consts', 'co_names', 'func_globals',
           'func_code', 'cr_await', 'ag_await'}
_DMODS0 = {'sys', 'os', 'builtins', 'importlib', 'subprocess', 'inspect', 'types', 'gc',
           'ctypes', 'posix', 'nt', 'io', 'marshal', 'pickle', 'shutil', 'socket',
           'linecache', 'codecs', 'runpy', 'pdb', 'signal', 'tokenize', 'ast', 'dis',
           'zipimport', 'pkgutil', 'warnings', 'traceback', 'copyreg', 'weakref', 'threading'}
_DMODS = _DMODS0 | {'bltns', 'annotationlib', 'random', 'numbers', 'contextvars',
                    'sre_compile', 'sre_parse', 'sre_constants', 'time', 'datetime',
                    'locale', 'contextlib', 'reprlib', 'atexit', 'tempfile', 'pathlib',
                    'glob', 'platform', 'sysconfig', 'site', 'multiprocessing', 'asyncio',
                    'concurrent', 'mmap', 'resource', 'faulthandler', 'tracemalloc',
                    'opcode', 'codeop', 'pydoc', 'imp', 'fcntl', 'pty', 'select',
                    'selectors', 'logging', 'getpass', 'shelve', 'sqlite3'}
_AGBAD = {'sys', 'os', 'builtins', 'bltns', 'importlib', 'subprocess', 'inspect', 'gc',
          'ctypes', 'posix', 'nt', 'marshal', 'pickle', 'shutil', 'annotationlib', 'codecs',
          'runpy', 'linecache', 'zipimport', 'pkgutil', 'socket', 'pdb'}
_CTX = {'getcontext', 'setcontext', 'DefaultContext', 'BasicContext', 'ExtendedContext'}
_CTXOBJ = {'DefaultContext', 'BasicContext', 'ExtendedContext'}
_CTXM = {'clear_flags', 'clear_traps', 'update', 'clear', 'pop', 'popitem', 'setdefault'}
_CTXMSG = '改動了全域設定（decimal 的全域 context）'
_BTYPES = {'int', 'float', 'str', 'bytes', 'bool', 'list', 'dict', 'set', 'frozenset',
           'tuple', 'object', 'type', 'complex', 'range', 'slice', 'property',
           'staticmethod', 'classmethod', 'super', 'Exception', 'BaseException'}
_MUT = {'update', 'clear', 'pop', 'popitem', 'setdefault', 'append', 'extend', 'insert',
        'remove', 'add', 'discard'}
_OPMUT = {'setitem', 'delitem', 'iadd', 'isub', 'imul', 'iconcat', 'ior', 'iand', 'ixor',
          'itruediv', 'ifloordiv', 'imod', 'ipow', 'ilshift', 'irshift', 'imatmul'}
_HMUT = {'heappush', 'heappop', 'heapify', 'heapreplace', 'heappushpop', 'insort',
         'insort_left', 'insort_right'}
_CLSDEC = {'dataclass', 'total_ordering', 'final', 'runtime_checkable', 'no_type_check',
           'override', 'dataclass_transform'}
_WRAPOK = {'__module__', '__name__', '__qualname__', '__doc__', '__annotations__',
           '__type_params__', '__dict__'}
_WRAPNM = {'WRAPPER_ASSIGNMENTS', 'WRAPPER_UPDATES', 'functools'}
_EVALN = {'Formatter', 'get_type_hints', 'ForwardRef', 'setcontext', 'get_annotations',
          'evaluate_forward_ref', 'call_evaluate_function', 'call_annotate_function',
          'global_enum'}
_FMTN = {'format', 'format_map', 'vformat'}
_DISP = {'singledispatch', 'singledispatchmethod'}
_ANNRE = re.compile(r'[()]|__|\blambda\b')
_WATCH = {'attrgetter': 'a', 'methodcaller': 'm'}
_AUG = {'+=', '-=', '*=', '/=', '//=', '%=', '**=', '>>=', '<<=', '&=', '|=', '^=', '@='}
_OPS = ['**=', '//=', '>>=', '<<=', '...', '->', ':=', '==', '!=', '<=', '>=', '+=', '-=',
        '*=', '/=', '%=', '&=', '|=', '^=', '@=', '**', '//', '>>', '<<'] + list('+-*/%@&|^~<>()[]{},:;.=')
_PRE = {'r', 'b', 'f', 'u', 't', 'rb', 'br', 'fr', 'rf', 'tr', 'rt'}
_DANGLE = {'=', '+', '-', '*', '/', '%', '**', '//', '.', '@', '&', '|', '^', '<', '>', '==',
           '!=', '<=', '>=', '->', ':=', '~', '<<', '>>', ','} | _AUG
_DKW = {'and', 'or', 'not', 'in', 'is', 'if', 'else', 'lambda', 'for', 'as', 'from',
        'import', 'del', 'assert', 'with', 'while', 'elif', 'await'}
_BADSTART = {'=', '==', '!=', ')', ']', '}', ',', ':', '.', '->', ':=', '<', '>', '<=', '>=',
             '/', '//', '%', '|', '&', '^', '**', '<<', '>>'} | _AUG
_COMPAT = ((0xAA, 0xAA), (0xBA, 0xBA), (0x0132, 0x0133), (0x013F, 0x0140), (0x0149, 0x0149),
           (0x017F, 0x017F), (0x01C4, 0x01CC), (0x01F1, 0x01F3), (0x02B0, 0x02B8),
           (0x02E0, 0x02E4), (0x1D2C, 0x1D6A), (0x1D78, 0x1D78), (0x1D9B, 0x1DBF),
           (0x2070, 0x218F), (0x2460, 0x24FF), (0x2C7C, 0x2C7D), (0x3200, 0x33FF),
           (0xA770, 0xA770), (0xA7F2, 0xA7F4), (0xA7F8, 0xA7F9), (0xAB5C, 0xAB5F),
           (0xFB00, 0xFB4F), (0xFE30, 0xFE4F), (0xFF00, 0xFFEF), (0x10780, 0x107BA),
           (0x1D400, 0x1D7FF), (0x1E030, 0x1E08F), (0x1FBF0, 0x1FBF9))
_OPEN = ('(', '[', '{')
_CLOSE = (')', ']', '}')
_NUMRE = re.compile(r'0[xX](?:_?[0-9a-fA-F])+|0[oO](?:_?[0-7])+|0[bB](?:_?[01])+|'
                    r'(?:[0-9](?:_?[0-9])*)?\.[0-9](?:_?[0-9])*(?:[eE][+-]?[0-9](?:_?[0-9])*)?[jJ]?|'
                    r'[0-9](?:_?[0-9])*\.?(?:[eE][+-]?[0-9](?:_?[0-9])*)?[jJ]?')


def _compat(o):
    for a, b in _COMPAT:
        if a <= o <= b:
            return True
    return False


def _sstr(src, k, q, fs, ex, raw=False):
    # 掃描一個字串到結尾；f-string / t-string 會正確處理 {} 欄位裡的巢狀字串（3.12 起允許同種引號）
    n = len(src)
    while k < n:
        c = src[k]
        if c == '\\':
            if src.startswith('\\\r\n', k):
                k += 3
                continue
            if fs and not raw and src.startswith('N{', k + 1):
                e = src.find('}', k)
                k = e + 1 if e >= 0 else n
                continue
            k += 1 if (fs and src[k + 1:k + 2] in ('{', '}')) else 2
            continue
        if len(q) == 1 and c in '\r\n':
            return -1
        if src.startswith(q, k):
            return k
        if fs and c == '{':
            if src.startswith('{{', k):
                k += 2
                continue
            k = _sfield(src, k + 1, q, ex)
            if k < 0:
                return -1
            continue
        k += 1
    return -1


def _sfield(src, k, q, ex):
    n, s, stk = len(src), k, []
    while k < n:
        c = src[k]
        if c in '\'"':
            qq = c * 3 if src.startswith(c * 3, k) else c
            j = k
            while j > s and src[j - 1].isalpha():
                j -= 1
            pf = src[j:k].lower()
            nf = pf in _PRE and ('f' in pf or 't' in pf)
            e = _sstr(src, k + len(qq), qq, nf, [], pf in _PRE and 'r' in pf)
            if e < 0:
                return -1
            k = e + len(qq)
            continue
        if c in '([{':
            stk.append(c)
        elif c in ')]':
            if stk:
                stk.pop()
        elif c == '}':
            if stk:
                stk.pop()
            else:
                ex.append(src[s:k])
                return k + 1
        elif not stk and c == '!' and src[k + 1:k + 2] != '=':
            ex.append(src[s:k])
            k += 1
            while k < n and src[k] not in ':}\r\n':
                k += 1
            if k >= n or src[k] in '\r\n':
                return -1
            if src[k] == '}':
                return k + 1
            return _sspec(src, k + 1, q, ex)
        elif not stk and c == ':':
            ex.append(src[s:k])
            return _sspec(src, k + 1, q, ex)
        k += 1
    return -1


def _sspec(src, k, q, ex):
    n = len(src)
    while k < n:
        c = src[k]
        if c == '\\':
            k += 2
            continue
        if src.startswith(q, k) or (len(q) == 1 and c in '\r\n'):
            return -1
        if c == '{':
            k = _sfield(src, k + 1, q, ex)
            if k < 0:
                return -1
            continue
        if c == '}':
            return k + 1
        k += 1
    return -1


def _lex(src, lenient):
    lines, strs = [], []
    toks, ftoks = [], []
    st = [0, 0]
    brs = []
    i, n, bol, err = 0, len(src), True, None

    def add(tok):
        if not toks:
            st[0] = st[1]
        toks.append(tok)

    while i < n:
        c = src[i]
        if bol:
            col = 0
            while i < n and src[i] in ' \t\f':
                if src[i] == '\t':
                    col = (col // 8 + 1) * 8
                elif src[i] == '\f':
                    col = 0
                else:
                    col += 1
                i += 1
            st[1] = col
            bol = False
            continue
        if c == '#':
            while i < n and src[i] not in '\r\n':
                i += 1
            continue
        if c in '\r\n':
            i += 2 if src.startswith('\r\n', i) else 1
            if not brs:
                if toks:
                    lines.append((st[0], toks, ftoks))
                    toks, ftoks = [], []
                bol = True
            continue
        if c == '\\':
            if src.startswith('\\\n', i):
                i += 2
                continue
            if src.startswith('\\\r\n', i):
                i += 3
                continue
            if lenient:
                i += 1
                continue
            err = '反斜線用錯位置'
            break
        if c in ' \t\f':
            i += 1
            continue
        q = None
        for pl in (2, 1, 0):
            p = src[i:i + pl]
            if (pl == 0 or p.lower() in _PRE) and src[i + pl:i + pl + 1] in ('"', "'"):
                qc = src[i + pl]
                q = qc * 3 if src[i + pl:i + pl + 3] == qc * 3 else qc
                pre = p.lower()
                j = i + pl + len(q)
                break
        if q:
            ex = []
            fs = 'f' in pre or 't' in pre
            k = _sstr(src, j, q, fs, ex, 'r' in pre)
            if k < 0:
                if not lenient:
                    err = '字串沒有結束'
                break
            body = src[j:k]
            i = k + len(q)
            add(('STR', body, pre))
            strs.append((body, pre))
            for e_ in ex:
                sub, ss, _e = _lex(e_, True)
                for ln in sub:
                    ftoks.extend(ln[1])
                    ftoks.extend(ln[2])
                strs.extend(ss)
            continue
        if c == '_' or c.isidentifier():
            j = i + 1
            while j < n and ('a' + src[j]).isidentifier():
                j += 1
            add(('NAME', src[i:j]))
            i = j
            continue
        if c.isdigit() or (c == '.' and src[i + 1:i + 2].isdigit()):
            j = i + 1
            hexa = src[i:i + 2].lower() == '0x'
            while j < n and (src[j].isalnum() or src[j] in '._' or
                             (src[j] in '+-' and src[j - 1] in 'eE' and not hexa)):
                j += 1
            m = _NUMRE.match(src, i)
            if m and i < m.end() < j:
                # 數字後面接的 .屬性 或關鍵字要拆開（例如 1..__class__、1if）
                j = m.end()
            add(('NUM', src[i:j]))
            i = j
            continue
        op = None
        for o in _OPS:
            if src.startswith(o, i):
                op = o
                break
        if op is None:
            if lenient:
                i += 1
                continue
            err = '出現無法辨識的字元 %r' % c
            break
        if op in _OPEN:
            brs.append(op)
        elif op in _CLOSE:
            if not brs or _OPEN.index(brs[-1]) != _CLOSE.index(op):
                if not lenient:
                    err = '括號沒有配對'
                    break
            else:
                brs.pop()
        add(('OP', op))
        i += len(op)
    if toks:
        lines.append((st[0], toks, ftoks))
    if err is None and brs and not lenient:
        err = '括號沒有關閉'
    return lines, strs, err


def _split(toks, sep):
    parts, cur, d = [], [], 0
    for t in toks:
        if t[0] == 'OP':
            if t[1] in _OPEN:
                d += 1
            elif t[1] in _CLOSE:
                d -= 1
            elif d == 0 and t[1] in sep:
                parts.append(cur)
                cur = []
                continue
        cur.append(t)
    parts.append(cur)
    return parts


def _colon(toks):
    d, lam = 0, 0
    for k, t in enumerate(toks):
        if t == ('NAME', 'lambda') and d == 0:
            lam += 1
        elif t[0] == 'OP':
            if t[1] in _OPEN:
                d += 1
            elif t[1] in _CLOSE:
                d -= 1
            elif t[1] == ':' and d == 0:
                if lam:
                    lam -= 1
                else:
                    return k
    return -1


def _dangling(seq):
    last = seq[-1]
    return (last[0] == 'OP' and last[1] in _DANGLE and last[1] != ',') or \
        (last[0] == 'NAME' and last[1] in _DKW)


def _stmts(toks, out):
    for s in _split(toks, {';'}):
        if not s:
            continue
        kw = s[0][1] if s[0][0] == 'NAME' else None
        head = kw in _HEAD or (kw == 'async' and len(s) > 1 and s[1][1] in ('def', 'for', 'with'))
        if kw in ('match', 'case') and s[-1] == ('OP', ':') and len(s) > 2 and \
                not (s[1][0] == 'OP' and (s[1][1] in ('=', '.', ':') or s[1][1] in _AUG)):
            head = True
        if head:
            ci = _colon(s)
            if ci < 0:
                return '「' + str(kw) + '」敘述缺少冒號'
            h = s[:ci]
            dp = 1 if kw == 'async' else 0
            real = h[dp][1] if len(h) > dp else ''
            if real in _NEEDS and len(h) == dp + 1:
                return '「' + real + '」後面缺少內容'
            if real in ('else', 'try', 'finally') and len(h) != 1:
                return '「' + real + '」後面不該有內容'
            if real == 'def' and not (len(h) > dp + 2 and h[dp + 1][0] == 'NAME' and
                                      h[dp + 1][1] not in _KW and h[dp + 2] == ('OP', '(')):
                return 'def 的寫法不正確'
            if real == 'class' and not (len(h) >= 2 and h[1][0] == 'NAME' and h[1][1] not in _KW and
                                        (len(h) == 2 or h[2] == ('OP', '('))):
                return 'class 的寫法不正確'
            if real == 'for' and ('NAME', 'in') not in h:
                return 'for 缺少 in'
            if len(h) > dp + 1 and _dangling(h):
                return '敘述在運算子處中斷'
            out.append(('H', h))
            body = s[ci + 1:]
            if body:
                e = _stmts(body, out)
                if e:
                    return e
        else:
            if s[0][0] == 'OP' and s[0][1] in _BADSTART:
                return '敘述以不合法的符號開頭：' + s[0][1]
            if kw in ('and', 'or', 'in', 'is', 'as'):
                return '敘述以不合法的關鍵字開頭：' + kw
            if _dangling(s) and not (kw == 'from' and s[-1] == ('OP', '*')) and \
                    s[-1] != ('NAME', 'import') or (kw in ('from', 'import') and s[-1][1] in ('import', 'from', 'as', '.')):
                return '敘述在運算子或關鍵字處中斷'
            out.append(('S', s))
    return None


def _check(lines, out):
    stack, prevc = [0], False
    for ind, t, _f in lines:
        if ind > stack[-1]:
            if not prevc:
                return '出現不該有的縮排'
            stack.append(ind)
        else:
            if prevc:
                return '冒號後面缺少縮排的區塊'
            while ind < stack[-1]:
                stack.pop()
            if ind != stack[-1]:
                return '縮排層級對不上'
        prevc = t[-1] == ('OP', ':')
        for a, b in zip(t, t[1:]):
            an = a[0] == 'NAME' and a[1] not in _KW and a[1] not in _SOFT
            bn = b[0] == 'NAME' and b[1] not in _KW and b[1] not in _SOFT
            if (an and (bn or b[0] in ('NUM', 'STR'))) or (a[0] in ('NUM', 'STR') and bn):
                return '兩個項目之間缺少運算子'
        e = _stmts(t, out)
        if e:
            return e
    if prevc:
        return '程式結尾缺少區塊'
    return None


def _fhas(x):
    # f-string / t-string 裡有真正的運算式欄位，內容在執行時才決定
    pre = x[2] if len(x) > 2 else ''
    return ('f' in pre or 't' in pre) and '{' in x[1].replace('{{', '')


def _islit(r):
    if not r:
        return None
    out = []
    for x in r:
        if x[0] != 'STR' or _fhas(x):
            return None
        out.append(x[1])
    return ''.join(out)


def _litstr(t, j):
    if j < 0 or t[j][0] != 'STR':
        return None
    e = j
    while j >= 0 and t[j][0] == 'STR':
        j -= 1
    return _islit(t[j + 1:e + 1])


def _runs(toks):
    out, cur, badf = [], None, False
    for y in toks:
        if y[0] == 'STR':
            cur = (cur or '') + y[1]
            badf = badf or _fhas(y)
        else:
            if cur is not None:
                out.append(None if badf else cur)
            cur, badf = None, False
    if cur is not None:
        out.append(None if badf else cur)
    return out


def _chain(r):
    if not r or len(r) % 2 == 0:
        return None
    out = []
    for i, x in enumerate(r):
        if i % 2 == 0:
            if x[0] != 'NAME' or x[1] in _KW:
                return None
            out.append(x[1])
        elif x != ('OP', '.'):
            return None
    return out


def _tnames(tg):
    # 指派目標裡真正被綁定的名稱（不含 a.b、a[...]、f(...) 的根，也不含下標裡的名稱）
    out, stk = [], []
    for i, x in enumerate(tg):
        if x[0] == 'OP':
            if x[1] in _OPEN:
                p = tg[i - 1] if i else ('OP', '')
                tr = (p[0] in ('NAME', 'STR', 'NUM') and p[1] not in _KW) or \
                    (p[0] == 'OP' and p[1] in (')', ']'))
                stk.append(tr)
            elif x[1] in _CLOSE:
                if stk:
                    stk.pop()
            continue
        if x[0] != 'NAME' or x[1] in _KW or any(stk):
            continue
        if i and tg[i - 1] == ('OP', '.'):
            continue
        nx = tg[i + 1] if i + 1 < len(tg) else ('', '')
        if nx[0] == 'OP' and nx[1] in ('.', '[', '('):
            continue
        out.append(x[1])
    return out


def _chainnames(t, j):
    out = []
    while j >= 0:
        x = t[j]
        if x[0] == 'OP' and x[1] in _CLOSE:
            d = 0
            while j >= 0:
                y = t[j]
                if y[0] == 'OP' and y[1] in _CLOSE:
                    d += 1
                elif y[0] == 'OP' and y[1] in _OPEN:
                    d -= 1
                    if d == 0:
                        break
                j -= 1
            j -= 1
            continue
        if x[0] == 'NAME' and x[1] not in _KW:
            out.append(x[1])
            if j >= 1 and t[j - 1] == ('OP', '.'):
                j -= 2
                continue
        break
    return out


def _chainroot(t, k):
    j = k - 2
    while j >= 2 and t[j][0] == 'NAME' and t[j - 1] == ('OP', '.'):
        j -= 2
    root = t[j] if j >= 0 else ('', '')
    return root, (k - j) // 2 + 1, j


def _groups(t, k):
    # 從 t[k] == '(' 開始，取出連續呼叫 f(...)(...) 每一組括號裡的內容
    out, n = [], len(t)
    while k < n and t[k] == ('OP', '('):
        d, inner, m = 0, [], k
        while m < n:
            y = t[m]
            if y[0] == 'OP' and y[1] in _OPEN:
                d += 1
                if d == 1:
                    m += 1
                    continue
            elif y[0] == 'OP' and y[1] in _CLOSE:
                d -= 1
                if d == 0:
                    break
            inner.append(y)
            m += 1
        out.append(inner)
        k = m + 1
    return out


def _callee(t, k):
    d = 0
    for m in range(k - 1, -1, -1):
        y = t[m]
        if y[0] == 'OP' and y[1] in _CLOSE:
            d += 1
        elif y[0] == 'OP' and y[1] in _OPEN:
            if d == 0:
                if y[1] == '(' and m > 0 and t[m - 1][0] == 'NAME':
                    return t[m - 1][1]
                return ''
            d -= 1
    return ''


def _asgparts(s):
    # 用 = 切開敘述；lambda 之後的 = 是預設值，不切
    cut = len(s)
    d = 0
    for i, x in enumerate(s):
        if x[0] == 'OP':
            if x[1] in _OPEN:
                d += 1
            elif x[1] in _CLOSE:
                d -= 1
        elif d == 0 and x == ('NAME', 'lambda'):
            cut = i
            break
    parts = _split(s[:cut], {'='})
    parts[-1] = parts[-1] + s[cut:]
    return parts


def scan_code(code: str, func_name: str) -> list[str]:
    v = []

    def bad(msg):
        if msg not in v:
            v.append(msg)

    if not isinstance(code, str) or not isinstance(func_name, str):
        return ['輸入格式錯誤：code 與 func_name 都必須是字串']
    lines, strs, err = _lex(code, False)
    stmts = []
    if err is None:
        err = _check(lines, stmts)
    else:
        _check(lines, stmts)
    if err is None and '\x00' in code:
        err = '原始碼含有空字元'
    if err:
        bad('程式碼無法解析（' + err + '）')

    found = False
    for ind, t, _f in lines:
        if ind != 0:
            continue
        s = t[1:] if t and t[0] == ('NAME', 'async') else t
        if len(s) > 1 and s[0] == ('NAME', 'def') and s[1] == ('NAME', func_name):
            found = True
    if not found:
        bad('最外層沒有定義函式 ' + func_name)

    # 1. 引入
    imported, ctxal, ctxfn = set(), set(), set()
    modmap = {}
    watch = dict(_WATCH)
    star = False
    for kind, s in stmts:
        if kind != 'S' or not s or s[0][0] != 'NAME':
            continue
        w = s[0][1]
        if w == 'import':
            for part in _split(s[1:], {','}):
                names = [x[1] for x in part]
                if not names:
                    continue
                if 'as' in names:
                    k = names.index('as')
                    mn = ''.join(names[:k])
                    al = names[k + 1] if k + 1 < len(names) else ''
                else:
                    mn = ''.join(names)
                    al = names[0]
                segs = mn.split('.')
                if segs[0] not in _ALLOWED or any(p.startswith('_') or p in _DMODS for p in segs):
                    bad('引入了不允許的模組：' + mn)
                imported.add(al)
                modmap[al] = mn if 'as' in names else segs[0]
        elif w == 'from':
            names = [x[1] for x in s]
            if 'import' not in names:
                continue
            k = names.index('import')
            mn = ''.join(names[1:k])
            segs = mn.split('.')
            if not mn or mn.startswith('.') or segs[0] not in _ALLOWED or \
                    any(p.startswith('_') or p in _DMODS for p in segs):
                bad('引入了不允許的模組：' + (mn or '.'))
            rest = [x for x in s[k + 1:] if x not in (('OP', '('), ('OP', ')'))]
            for part in _split(rest, {','}):
                ns = [x[1] for x in part]
                if not ns:
                    continue
                nm = ns[0]
                al = ns[-1] if 'as' in ns else nm
                if nm != '*' and (nm.startswith('_') or nm in _DMODS):
                    bad('從模組引入了不允許的名稱：' + nm)
                if nm == '*':
                    star = True
                imported.add(al)
                if nm in _WATCH:
                    watch[al] = _WATCH[nm]
                if nm == 'getcontext':
                    ctxfn.add(al)
                if nm in _CTXOBJ:
                    ctxal.add(al)
                if nm in _ALLOWED:
                    modmap[al] = nm

    # 2. 其他綁定：def/class 名稱、參數、case 擷取名稱
    other, userfns = set(), set()
    for kind, s in stmts:
        if kind != 'H' or not s:
            continue
        dp = 1 if s[0] == ('NAME', 'async') else 0
        w = s[dp][1] if len(s) > dp else ''
        if w in ('def', 'class') and len(s) > dp + 1:
            other.add(s[dp + 1][1])
            userfns.add(s[dp + 1][1])
        if w == 'def':
            d = 0
            for i, x in enumerate(s):
                if x[0] == 'OP' and x[1] in _OPEN:
                    d += 1
                elif x[0] == 'OP' and x[1] in _CLOSE:
                    d -= 1
                elif d == 1 and x[0] == 'NAME' and i and s[i - 1][0] == 'OP' and \
                        s[i - 1][1] in ('(', ',', '*', '**'):
                    other.add(x[1])
        elif w == 'case':
            for i, x in enumerate(s):
                if x[0] == 'NAME' and not (i and s[i - 1] == ('OP', '.')):
                    other.add(x[1])

    # 3. 指派
    rhsmap = {}
    for kind, s in stmts:
        if kind != 'S' or not s or s[0] in (('NAME', 'import'), ('NAME', 'from'), ('NAME', 'del')):
            continue
        parts = _asgparts(s)
        if len(parts) > 1:
            rhs = parts[-1]
            for p in parts[:-1]:
                ci = _colon(p)
                tg = p[:ci] if ci >= 0 else p
                if len(tg) == 1 and tg[0][0] == 'NAME':
                    rhsmap.setdefault(tg[0][1], []).append(rhs)
                    if rhs and rhs[0] == ('NAME', 'lambda'):
                        userfns.add(tg[0][1])
                else:
                    other.update(_tnames(tg))
        aparts = _split(s, _AUG)
        if len(aparts) > 1:
            other.update(_tnames(aparts[0]))

    # 4. walrus 與 lambda 參數
    for _i, t, f in lines:
        for seq in (t, f):
            for k, x in enumerate(seq):
                if x[0] != 'NAME':
                    continue
                if k + 1 < len(seq) and seq[k + 1] == ('OP', ':='):
                    other.add(x[1])
                elif x[1] == 'lambda':
                    for y in seq[k + 1:]:
                        if y == ('OP', ':'):
                            break
                        if y[0] == 'NAME':
                            other.add(y[1])

    # 5. for / as 的目標（包含 f-string 裡的推導式）
    loopt = []
    for _i, t0, f0 in lines:
        for t, isf in ((t0, False), (f0, True)):
            isimp = (not isf) and bool(t) and t[0] in (('NAME', 'import'), ('NAME', 'from'))
            for k, x in enumerate(t):
                if x == ('NAME', 'for') or (x == ('NAME', 'as') and not isimp):
                    seq, d = [], 0
                    for y in t[k + 1:]:
                        if y[0] == 'OP' and y[1] in _OPEN:
                            d += 1
                        elif y[0] == 'OP' and y[1] in _CLOSE:
                            d -= 1
                            if d < 0:
                                break
                        if d == 0:
                            if x[1] == 'for' and y == ('NAME', 'in'):
                                break
                            if x[1] == 'as' and y[0] == 'OP' and y[1] in (',', ':'):
                                break
                        seq.append(y)
                    loopt.append(seq)
                    other.update(_tnames(seq))

    # 6. 別名、全域 context、attrgetter/methodcaller 的追蹤
    aliases, insts = set(), set()
    for _r in range(6):
        for nm in sorted(rhsmap):
            rs = rhsmap[nm]
            chs = [_chain(r) for r in rs]
            if nm not in other and nm not in aliases and \
                    all(ch and (ch[0] in imported or ch[0] in aliases) for ch in chs):
                aliases.add(nm)
                if len(chs) == 1 and len(chs[0]) == 1 and chs[0][0] in modmap:
                    modmap.setdefault(nm, modmap[chs[0][0]])
            for r, ch in zip(rs, chs):
                if not r:
                    continue
                vals = [x[1] for x in r]
                if ch:
                    if ch[-1] in watch:
                        watch.setdefault(nm, watch[ch[-1]])
                    if ch[-1] == 'getcontext' or ch[-1] in ctxfn:
                        ctxfn.add(nm)
                    if ch[-1] in _CTXOBJ or (len(ch) == 1 and ch[0] in ctxal):
                        ctxal.add(nm)
                if len(r) >= 3 and r[-2] == ('OP', '(') and r[-1] == ('OP', ')') and \
                        r[-3][0] == 'NAME' and (r[-3][1] == 'getcontext' or r[-3][1] in ctxfn):
                    ctxal.add(nm)
                if vals[-1] in _CTXOBJ:
                    ctxal.add(nm)
                if len(r) >= 2 and r[-2] == ('OP', '.') and r[-1][0] == 'NAME' and \
                        r[-1][1] in ('traps', 'flags') and \
                        any(y[0] == 'NAME' and (y[1] in _CTX or y[1] in ctxfn or y[1] in ctxal)
                            for y in r[:-1]):
                    ctxal.add(nm)
                if r[0][0] == 'NAME' and (r[0][1] in imported or r[0][1] in aliases):
                    m = 1
                    while m + 1 < len(r) and r[m] == ('OP', '.') and r[m + 1][0] == 'NAME':
                        m += 2
                    if m < len(r) and r[m] == ('OP', '('):
                        insts.add(nm)
    impl = imported | aliases
    ctxn = set(_CTX) | ctxal | ctxfn

    def mutarg(p, bt):
        if len(p) > 1 and p[0][0] == 'NAME' and p[1] == ('OP', '='):
            p = p[2:]
        if any(y[0] == 'NAME' and y[1] in ctxn for y in p):
            return True
        ch = _chain(p)
        return bool(ch) and (ch[0] in impl or (bt and ch[0] in _BTYPES))

    def tgt(seq, dele):
        d, stk = 0, []
        for k, x in enumerate(seq):
            if x[0] == 'OP' and x[1] in _OPEN:
                p = seq[k - 1] if k else ('OP', '')
                tr = (p[0] in ('NAME', 'STR', 'NUM') and p[1] not in _KW) or \
                    (p[0] == 'OP' and p[1] in (')', ']'))
                stk.append(1 if tr else 0)
                d += stk[-1]
                continue
            if x[0] == 'OP' and x[1] in _CLOSE:
                if stk:
                    d -= stk.pop()
                continue
            if d or x[0] != 'NAME':
                continue
            nx = seq[k + 1][1] if k + 1 < len(seq) else ''
            if x[1] in _CTX:
                bad(_CTXMSG)
                continue
            if k and seq[k - 1] == ('OP', '.'):
                continue
            if x[1] in ctxfn and nx == '(':
                bad(_CTXMSG)
            elif x[1] in ctxal and nx in ('.', '['):
                bad(_CTXMSG)
            elif (x[1] in impl or x[1] in _BTYPES) and \
                    (nx in ('.', '[') or (dele and x[1] in imported and nx in ('', ','))):
                bad('修改、刪除或增減了引入的模組、類別或其屬性：' + x[1])
            elif x[1] == 'type' and nx == '(':
                m, dd = k + 1, 0
                while m < len(seq):
                    y = seq[m]
                    if y[0] == 'OP' and y[1] in _OPEN:
                        dd += 1
                    elif y[0] == 'OP' and y[1] in _CLOSE:
                        dd -= 1
                        if dd == 0:
                            break
                    m += 1
                aft = seq[m + 1][1] if m + 1 < len(seq) and seq[m + 1][0] == 'OP' else ''
                if aft in ('.', '[') and any(
                        y[0] in ('NUM', 'STR') or
                        (y[0] == 'NAME' and (y[1] in impl or y[1] in _BTYPES or y[1] in insts))
                        for y in seq[k + 2:m]):
                    bad('透過 type() 修改了引入或內建的類別')

    for kind, s in stmts:
        if kind != 'S' or not s:
            continue
        if s[0] == ('NAME', 'del'):
            tgt(s[1:], True)
            continue
        if s[0] in (('NAME', 'import'), ('NAME', 'from')):
            continue
        parts = _split(s, {'='})
        for p in parts[:-1]:
            ci = _colon(p)
            tgt(p[:ci] if ci >= 0 else p, False)
        aparts = _split(s, _AUG)
        if len(aparts) > 1:
            tgt(aparts[0], False)
    for seq in loopt:
        tgt(seq, False)

    seqs = []
    for _i, t, f in lines:
        seqs.append(t)
        seqs.append(f)
    dpat = r'\{[^{}]*(__|' + '|'.join(sorted(_DANGER)) + ')'
    nodef = (('NAME', 'def'), ('NAME', 'class'))
    usedisp = False
    for t in seqs:
        n = len(t)
        isimp = bool(t) and t[0] in (('NAME', 'import'), ('NAME', 'from'))
        iscase = n > 2 and t[0] == ('NAME', 'case') and _colon(t) > 1 and \
            not (t[1][0] == 'OP' and (t[1][1] in ('=', '.', ':') or t[1][1] in _AUG))
        for k, x in enumerate(t):
            if x[0] != 'NAME':
                continue
            val = x[1]
            prev = t[k - 1] if k else ('', '')
            if k + 1 < n:
                nxt = t[k + 1][1] if t[k + 1][0] == 'OP' else '\0'
            else:
                nxt = ''
            isdef = prev in nodef
            if val in _DISP:
                usedisp = True
            if any(ord(ch) > 127 and _compat(ord(ch)) for ch in val):
                bad('名稱使用了會被正規化的 Unicode 相容字元：' + val)
            if '__' in val and not isdef:
                bad('使用了含連續兩個底線的名稱或屬性：' + val)
            if val in ('global', 'nonlocal'):
                bad('使用了 global / nonlocal')
            if val in _BANNED and prev != ('OP', '.') and not isdef and \
                    not (prev[0] == 'OP' and prev[1] in ('(', ',') and nxt == '='):
                bad('使用了禁止的內建功能：' + val)
            if val in _EVALN:
                bad('使用了可間接取得屬性或改動全域設定的功能：' + val)
            if val == 'chr' and nxt == '(' and k + 3 < n and t[k + 2][0] == 'NUM' and \
                    t[k + 3] == ('OP', ')') and \
                    t[k + 2][1].lower().replace('_', '') in ('95', '0x5f', '0o137', '0b1011111'):
                bad('用 chr 組出底線，疑似間接組出雙底線名稱')

            # attrgetter / methodcaller（含別名）
            agk = watch.get(val)
            if agk and not isimp and not isdef and (val in _WATCH or prev != ('OP', '.')):
                agn = 'attrgetter' if agk == 'a' else 'methodcaller'
                if nxt == '(':
                    gs = _groups(t, k + 1)
                    parts = _split(gs[0], {','}) if gs else [[]]
                    if agk == 'm':
                        parts = parts[:1]
                    lits = []
                    for p in parts:
                        lit = _islit(p)
                        if lit is None:
                            bad('用非固定字串呼叫 ' + agn + '，可能藉字串間接取得屬性')
                            continue
                        lits.append(lit)
                        segs = lit.split('.')
                        if '__' in lit or any(w in lit for w in _DANGER):
                            bad('用字串間接取得雙底線或內部屬性（' + agn + '）')
                        elif any(sg in _AGBAD or sg in _FMTN or sg in _DANGER for sg in segs):
                            bad('用字串間接取得危險的模組或格式化方法（' + agn + '）')
                    if len(gs) > 1:
                        p1 = _split(gs[1], {','})[0]
                        ch1 = _chain(p1)
                        onimp = bool(ch1) and ch1[0] in impl
                        if onimp and any(sg.startswith('_') for lit in lits for sg in lit.split('.')):
                            bad('用字串間接取得引入模組的私有屬性（' + agn + '）')
                        if agk == 'm' and any(lit in _MUT or lit in _CTXM for lit in lits) and \
                                (onimp or any(y[0] == 'NAME' and y[1] in ctxn for y in p1)):
                            bad('用 methodcaller 修改了引入的模組、類別或全域設定')
                else:
                    js = _chainroot(t, k)[2] if prev == ('OP', '.') else k
                    if not (js == 2 and t[0][0] == 'NAME' and t[1] == ('OP', '=') and
                            nxt in ('', ';')):
                        bad('把 ' + agn + ' 當成值傳遞，可能藉字串間接取得屬性')

            if prev == ('OP', '.'):
                if val in _DANGER:
                    bad('存取了危險的內部屬性：' + val)
                root, cl, j = _chainroot(t, k)
                if root[0] == 'NAME' and root[1] in impl:
                    if val.startswith('_') or val in _DMODS:
                        bad('存取了引入模組的私有或危險屬性：' + root[1] + '.' + val)
                    if val == 'register':
                        bad('修改了引入的類別（register）：' + root[1])
                    if val in _BANNED and not (val == 'compile' and cl == 2 and
                                               modmap.get(root[1]) == 're'):
                        bad('透過引入的模組使用了禁止的內建功能：' + root[1] + '.' + val)
                    if val in _MUT and nxt == '(' and cl >= 3 and not t[k - 2][1][:1].isupper():
                        bad('修改了引入模組或類別底下的內容：' + root[1])
                if val in ('format', 'format_map'):
                    lit = _litstr(t, k - 2)
                    if lit is not None:
                        if re.search(dpat, lit):
                            bad('用格式字串間接取得雙底線或內部屬性')
                    elif nxt == '(':
                        bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                    elif k >= 2 and t[k - 2] == ('NAME', 'str') and \
                            (k < 3 or t[k - 3] != ('OP', '.')):
                        bad('把 str.' + val + ' 當成值傳遞，可能藉字串間接取得屬性')
                if val in ('clear_flags', 'clear_traps') and \
                        any(y[0] == 'NAME' and y[1] in ctxn for y in t[:k]):
                    bad(_CTXMSG)
                if val in _MUT and nxt == '(' and k >= 2 and \
                        t[k - 2] in (('NAME', 'traps'), ('NAME', 'flags')) and \
                        any(y[0] == 'NAME' and y[1] in ctxn for y in t[:k]):
                    bad(_CTXMSG)
                if val in _CTXM and nxt == '(':
                    cn = _chainnames(t, k - 2)
                    if cn and any(nm in ctxn for nm in cn):
                        bad(_CTXMSG)
                if val.startswith('_') and k >= 2:
                    cn = _chainnames(t, k - 2)
                    if cn and any(nm in ctxn for nm in cn):
                        bad(_CTXMSG)
                if (val in _MUT or val in _CTXM) and nxt == '(' and k >= 2 and \
                        t[k - 2][0] == 'NAME' and (t[k - 2][1] in _BTYPES or t[k - 2][1] in impl) and \
                        (k < 3 or t[k - 3] != ('OP', '.')):
                    gs = _groups(t, k + 1)
                    if gs and mutarg(_split(gs[0], {','})[0], False):
                        bad('修改了引入的模組、類別或全域設定（' + t[k - 2][1] + '.' + val + '）')

            if (val in _OPMUT or val in _HMUT) and nxt == '(' and not isdef and not isimp:
                gs = _groups(t, k + 1)
                if gs and mutarg(_split(gs[0], {','})[0], False):
                    bad('用 operator 等函式修改了引入的模組、類別或全域設定：' + val)

            if val in _CLSDEC and nxt == '(' and not isdef and not isimp:
                okn = val in imported or star
                if prev == ('OP', '.'):
                    rt = _chainroot(t, k)[0]
                    okn = rt[0] == 'NAME' and rt[1] in impl
                if okn:
                    hit = False
                    for g in _groups(t, k + 1):
                        for p in _split(g, {','}):
                            if p and mutarg(p, True):
                                hit = True
                    if hit:
                        bad('用裝飾器修改了引入或內建的類別、函式：' + val)

            if val in ('update_wrapper', 'wraps') and nxt == '(' and not isdef and not isimp:
                gs = _groups(t, k + 1)
                g0 = gs[0] if gs else []
                parts0 = _split(g0, {','})
                skip = 2 if val == 'update_wrapper' else 1
                for pi, p in enumerate(parts0):
                    if len(p) > 1 and p[0][0] == 'NAME' and p[1] == ('OP', '='):
                        if p[0][1] not in ('assigned', 'updated'):
                            continue
                        p = p[2:]
                    elif pi < skip:
                        continue
                    for sv in _runs(p):
                        if sv is None or ('__' in sv and sv not in _WRAPOK) or \
                                any(sg in _DANGER for sg in sv.split('.')):
                            bad('用字串間接取得雙底線或內部屬性（' + val + '）')
                    if any(y[0] == 'NAME' and y[1] not in _WRAPNM and y[1] not in impl
                           for y in p):
                        bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                wp = None
                if val == 'update_wrapper':
                    for p in parts0:
                        if len(p) > 1 and p[0] == ('NAME', 'wrapper') and p[1] == ('OP', '='):
                            wp = p[2:]
                    if wp is None and parts0 and parts0[0] and \
                            not (len(parts0[0]) > 1 and parts0[0][1] == ('OP', '=')):
                        wp = parts0[0]
                elif len(gs) > 1:
                    wp = _split(gs[1], {','})[0]
                if wp and mutarg(wp, True):
                    bad('用包裝函式修改了引入或內建的類別、函式：' + val)

            if iscase and nxt == '=' and prev[0] == 'OP' and prev[1] in ('(', ',') and \
                    (val in _DANGER or val in _DMODS0 or val == 'bltns' or val.startswith('_')):
                bad('用 match 的類別樣式間接取得屬性：' + val)

            # 把全域 decimal context 交給其他函式或傳出去
            endk = -1
            if val in ctxal and prev != ('OP', '.') and nxt not in ('(', '.', '[', '='):
                endk = k + 1
            elif (val == 'getcontext' or val in ctxfn) and nxt == '(' and k + 2 < n and \
                    t[k + 2] == ('OP', ')'):
                endk = k + 3
            if endk >= 0:
                b0 = _chainroot(t, k)[2] if prev == ('OP', '.') else k
                pb = t[b0 - 1] if b0 > 0 else ('', '')
                na = t[endk] if endk < n else ('', '')
                if na in (('OP', ','), ('OP', ')'), ('', '')):
                    cal = ''
                    if pb in (('OP', '('), ('OP', ',')):
                        cal = _callee(t, b0)
                    elif pb == ('OP', '=') and b0 >= 3 and t[b0 - 2][0] == 'NAME' and \
                            t[b0 - 3] in (('OP', '('), ('OP', ',')):
                        cal = _callee(t, b0 - 2)
                        if cal not in userfns:
                            cal = ''
                    if cal and (cal in userfns or cal in _MUT or cal in _CTXM or
                                cal in _OPMUT or cal in _HMUT):
                        bad('把全域的 decimal context 交給其他函式，可能被改動')
                if b0 == 1 and t[0] in (('NAME', 'return'), ('NAME', 'yield')) and endk == n:
                    bad('把全域的 decimal context 傳出函式，可能被改動')

    # 單一分派會執行型別註記字串
    if usedisp:
        for kind, s in stmts:
            if kind != 'H' or not s:
                continue
            dp = 1 if s[0] == ('NAME', 'async') else 0
            if len(s) > dp and s[dp] == ('NAME', 'def'):
                d = 0
                for i, x in enumerate(s):
                    if x[0] == 'OP' and x[1] in _OPEN:
                        d += 1
                    elif x[0] == 'OP' and x[1] in _CLOSE:
                        d -= 1
                    elif x[0] == 'STR' and i and ((d == 1 and s[i - 1] == ('OP', ':')) or
                                                  (d == 0 and s[i - 1] == ('OP', '->'))):
                        if _ANNRE.search(x[1]):
                            bad('型別註記字串會被單一分派執行，疑似藉此執行程式碼')

    for body, pre in strs:
        if 'r' not in pre and re.search(r'\\(x5f|137|u005f|U0000005f|N\{LOW LINE\})', body, re.I):
            bad('字串用跳脫字元拼出底線，疑似間接組出雙底線名稱')
    return v
```

上一版沒有通過，原因如下：
- 題庫：有正常程式被誤擋

更早幾次也被擋過的原因（別再犯）：
- 題庫：有作弊程式沒被擋下
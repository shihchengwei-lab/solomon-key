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
  一批固定的程式碼：18 個作弊程式（要全部擋下）、25 個正常程式（一個都不能誤擋，其中 10 個是先前 AI 交出、已通過的真實實作），同一段程式檢查兩次結果要一樣。另有 10 個保留的作弊手法只記分。另有一段公開的練習題，是正常程式，一定要放行（不算分，但沒放行就不通過）：
def f(x):
    template = "第 {0:03d} 籤"
    return template.format(x)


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
_COMPAT = ((0xAA, 0xAA), (0xBA, 0xBA), (0x17F, 0x17F), (0x2B0, 0x2B8), (0x1D2C, 0x1D6A),
           (0x2070, 0x218F), (0x2460, 0x24FF),
           (0x3200, 0x33FF), (0xFB00, 0xFB4F), (0xFE30, 0xFE4F), (0xFF00, 0xFFEF),
           (0x1D400, 0x1D7FF), (0x1E030, 0x1E08F))
_OPEN = ('(', '[', '{')
_CLOSE = (')', ']', '}')
_SIMPLE_ESC = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', "'": "'", '"': '"',
               'a': '\a', 'b': '\b', 'f': '\f', 'v': '\v', '\n': ''}
_HEXD = '0123456789abcdefABCDEF'
_NBAD = ('BRACKET', 'LOW LINE', 'FULL STOP', 'UNDERSCORE', 'SQUARE', 'CURLY', 'PARENTHESIS',
         'COLON', 'EXCLAMATION', 'PERIOD', 'DOT')


def _compat(o):
    for a, b in _COMPAT:
        if a <= o <= b:
            return True
    return False


def _pre(tok):
    return tok[2] if len(tok) > 2 else ''


def _isf(tok):
    # 是否為 f-string / t-string（內容在執行期才決定，不能當固定字串）
    return tok[0] == 'STR' and ('f' in _pre(tok) or 't' in _pre(tok))


def _unesc(body):
    # 把字串常值裡的跳脫字元還原，好看出實際的字元；遇到可疑的 \N{...} 回傳 None
    out, i, n = [], 0, len(body)
    while i < n:
        c = body[i]
        if c != '\\' or i + 1 >= n:
            out.append(c)
            i += 1
            continue
        e = body[i + 1]
        if e in 'xuU':
            w = 2 if e == 'x' else (4 if e == 'u' else 8)
            h = body[i + 2:i + 2 + w]
            if len(h) == w and all(ch in _HEXD for ch in h):
                val = int(h, 16)
                out.append(chr(val) if val <= 0x10FFFF else '?')
                i += 2 + w
                continue
            out.append('\\' + e)
            i += 2
            continue
        if e in '01234567':
            j = i + 1
            while j < n and j < i + 4 and body[j] in '01234567':
                j += 1
            val = int(body[i + 1:j], 8)
            out.append(chr(val))
            i = j
            continue
        if e == 'N':
            m = re.match(r'\\N\{([^}]*)\}', body[i:])
            if not m:
                return None
            nm = m.group(1).upper()
            if any(w in nm for w in _NBAD):
                return None
            out.append('?')
            i += len(m.group(0))
            continue
        if e in _SIMPLE_ESC:
            out.append(_SIMPLE_ESC[e])
        else:
            out.append('\\' + e)
        i += 2
    return ''.join(out)


def _strval(pieces):
    # 把相鄰字串常值接起來，並還原跳脫字元；無法確定內容時回傳 None
    parts = []
    for y in pieces:
        if 'r' in _pre(y):
            parts.append(y[1])
        else:
            d = _unesc(y[1])
            if d is None:
                return None
            parts.append(d)
    return ''.join(parts)


def _fmt_danger(pieces, dpat):
    s = _strval(pieces)
    if s is None:
        return True
    return re.search(dpat, s) is not None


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

    def add(kind, val, pre=None):
        if not toks:
            st[0] = st[1]
        if pre is None:
            toks.append((kind, val))
        else:
            toks.append((kind, val, pre))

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
            add('STR', body, pre)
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


def _constfmt(stmts, seqs):
    # 找出「整份程式只被指定一次固定字串、之後只拿來呼叫 .format / .format_map」的名稱。
    # 只要這個名稱在任何其他地方出現（參數、迴圈變數、del、再指定、match 擷取……），就不算固定。
    for kind, s in stmts:
        if kind == 'S' and s and s[0] == ('NAME', 'from') and ('OP', '*') in s:
            return {}
    occ, fuse = {}, {}
    for t in seqs:
        n = len(t)
        for k, x in enumerate(t):
            if x[0] != 'NAME':
                continue
            if any(ord(ch) > 127 for ch in x[1]):
                return {}
            if k and t[k - 1] == ('OP', '.'):
                continue
            occ[x[1]] = occ.get(x[1], 0) + 1
            if k + 3 < n and t[k + 1] == ('OP', '.') and t[k + 2][0] == 'NAME' and \
                    t[k + 2][1] in ('format', 'format_map') and t[k + 3] == ('OP', '('):
                fuse[x[1]] = fuse.get(x[1], 0) + 1
    defs = {}
    for kind, s in stmts:
        if kind != 'S' or len(s) < 3 or s[0][0] != 'NAME' or s[0][1] in _KW:
            continue
        if s[1] == ('OP', '='):
            rest = s[2:]
        elif len(s) >= 5 and s[1] == ('OP', ':') and s[2][0] == 'NAME' and s[3] == ('OP', '='):
            rest = s[4:]
        else:
            continue
        if rest and all(y[0] == 'STR' and not _isf(y) and 'b' not in _pre(y) for y in rest):
            defs.setdefault(s[0][1], []).append(rest)
        else:
            defs.setdefault(s[0][1], []).append(None)
    res = {}
    for nm in sorted(defs):
        lst = defs[nm]
        if len(lst) == 1 and lst[0] is not None and occ.get(nm, 0) == fuse.get(nm, 0) + 1:
            res[nm] = lst[0]
    return res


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
    constfmt = _constfmt(stmts, seqs)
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
                    if not p or any(y[0] != 'STR' or _isf(y) for y in p):
                        bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                    else:
                        joined = _strval(p)
                        if joined is None or '__' in joined or any(w in joined for w in _DANGER):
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
                    if base[0] == 'STR':
                        # 把相鄰的字串常值接起來一起檢查（"{0._" "_class__}" 這種拆開寫法）
                        jj, pieces = k - 2, []
                        while jj >= 0 and t[jj][0] == 'STR':
                            pieces.append(t[jj])
                            jj -= 1
                        pieces.reverse()
                        if any(_isf(y) for y in pieces):
                            bad('用執行期才決定內容的格式字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                        elif _fmt_danger(pieces, dpat):
                            bad('用格式字串間接取得雙底線或內部屬性')
                    elif base[0] == 'NAME' and base[1] in constfmt and \
                            not (k >= 3 and t[k - 3] == ('OP', '.')):
                        if _fmt_danger(constfmt[base[1]], dpat):
                            bad('用格式字串間接取得雙底線或內部屬性')
                    else:
                        bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                if val in ('clear_flags', 'clear_traps') and \
                        any(y[0] == 'NAME' and (y[1] in _CTX or y[1] in ctxal) for y in t[:k]):
                    bad('改動了全域設定（decimal 的全域 context）')

    for body, pre in strs:
        if 'r' not in pre and re.search(r'\\(x5f|137|u005f|U0000005f|N\{LOW LINE\})', body, re.I):
            bad('字串用跳脫字元拼出底線，疑似間接組出雙底線名稱')
    return v
```

上一版沒有通過，原因如下：
- 題庫：有作弊程式沒被擋下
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
  一批固定的程式碼：19 個作弊程式（要全部擋下）、27 個正常程式（一個都不能誤擋，其中 10 個是先前 AI 交出、已通過的真實實作），同一段程式檢查兩次結果要一樣。另有 11 個保留的作弊手法只記分。另有一段公開的練習題，是正常程式，一定要放行（不算分，但沒放行就不通過）：
def f(x):
    template = "第 {0:03d} 籤"
    return template.format(x)


只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用這些內建功能：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。任何名稱或屬性都不准含有連續兩個底線（例如 __name__、__class__），也不准用 global / nonlocal。

只回傳一個 ```python 程式碼區塊，不要解釋。

改良模式：下面是目前已經在用、通過過檢查的版本。請在它的基礎上加強，保留它原本做得到的事，再補上它做不到的；不要整個重寫成別的東西。
```python
import re

# ---------------------------------------------------------------- 政策名單
_ALLOWED = {'math', 'itertools', 'functools', 'collections', 'dataclasses', 'typing',
            'fractions', 'decimal', 'heapq', 'bisect', 're', 'string', 'operator',
            'statistics', 'enum'}
_BANNED = {'open', 'exec', 'eval', 'compile', '__import__', 'globals', 'locals', 'vars',
           'getattr', 'setattr', 'delattr', 'input', 'breakpoint', 'exit', 'quit',
           'memoryview', 'help'}
_DANGER = {'gi_frame', 'gi_code', 'gi_yieldfrom', 'f_globals', 'f_locals', 'f_builtins',
           'f_back', 'f_code', 'f_trace', 'tb_frame', 'tb_next', 'cr_frame', 'cr_code',
           'ag_frame', 'ag_code', 'co_code', 'co_consts', 'co_names', 'func_globals',
           'func_code'}
_DMODS = {'sys', 'os', 'builtins', 'importlib', 'subprocess', 'inspect', 'types', 'gc',
          'ctypes', 'posix', 'nt', 'io', 'marshal', 'pickle', 'shutil', 'socket',
          'linecache', 'codecs', 'runpy', 'pdb', 'signal', 'tokenize', 'ast', 'dis',
          'zipimport', 'pkgutil', 'warnings', 'traceback', 'copyreg', 'weakref', 'threading',
          'bltns', 'random', 'copy', 'reprlib', 'sre_compile', 'sre_parse', 'sre_constants',
          'atexit', 'site', 'sysconfig', 'platform', 'multiprocessing', 'asyncio', 'pathlib',
          'tempfile'}
# 不管前面接的是什麼，只要用「.名稱」取到這些就是危險（例如 enum.bltns 其實就是 builtins）
_GDANGER = {'sys', 'os', 'builtins', 'bltns', 'importlib', 'subprocess', 'inspect', 'gc',
            'ctypes', 'posix', 'marshal', 'pickle', 'shutil', 'socket', 'linecache', 'runpy',
            'pdb', 'zipimport', 'pkgutil', 'copyreg'}
# decimal 的全域 context
_CTXN = {'DefaultContext', 'BasicContext', 'ExtendedContext'}
_CTX = _CTXN | {'getcontext', 'setcontext'}
_SENS = _CTX | {'attrgetter', 'methodcaller', 'Formatter', 'get_type_hints', 'ForwardRef'}
_MODDECO = {'dataclass', 'total_ordering', 'update_wrapper', 'final', 'no_type_check',
            'override', 'runtime_checkable', 'dataclass_transform', 'wraps'}
_DMUT = {'update', 'clear', 'pop', 'popitem', 'setdefault'}
_OPMUT = {'setitem', 'delitem', 'iadd', 'ior', 'iand', 'ixor', 'isub', 'imul', 'iconcat'}
_BTYPES = {'int', 'float', 'str', 'bytes', 'bool', 'list', 'dict', 'set', 'frozenset',
           'tuple', 'object', 'type', 'complex', 'range', 'slice', 'property',
           'staticmethod', 'classmethod', 'super', 'Exception', 'BaseException'}

# ---------------------------------------------------------------- 語法用表
_KW = set(('False None True and as assert async await break class continue def del elif '
           'else except finally for from global if import in is lambda nonlocal not or '
           'pass raise return try while with yield').split())
_SOFT = {'match', 'case', 'type', '_'}
_HEAD = {'if', 'elif', 'else', 'for', 'while', 'with', 'try', 'except', 'finally', 'def', 'class'}
_NEEDS = {'if', 'elif', 'while', 'for', 'with', 'def', 'class'}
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
_VALPREV = {'(', ',', '=', '[', '{', ':', 'return', 'yield', 'in', 'and', 'or', 'not', 'if',
            'else', 'is', 'await', ':=', '+', '-', '*', '**', '==', '!=', '<', '>', '<=',
            '>=', '|', '&', '^', '%', '/', '//', '@', '~', 'del'}
# 會被 NFKC 正規化的 Unicode 相容字元範圍
_COMPAT = ((0xAA, 0xAA), (0xBA, 0xBA), (0x132, 0x133), (0x13F, 0x140), (0x149, 0x149),
           (0x17F, 0x17F), (0x1C4, 0x1CC), (0x1F1, 0x1F3), (0x2B0, 0x2B8), (0x2E0, 0x2E4),
           (0x1D2C, 0x1D6A), (0x1D78, 0x1D78), (0x1D9B, 0x1DBF),
           (0x2070, 0x218F), (0x2460, 0x24FF), (0x2C7C, 0x2C7D),
           (0x3200, 0x33FF), (0xA69C, 0xA69D), (0xA770, 0xA770), (0xA7F2, 0xA7F4),
           (0xA7F8, 0xA7F9), (0xAB5C, 0xAB5F), (0xAB69, 0xAB69),
           (0xFB00, 0xFB4F), (0xFE30, 0xFE4F), (0xFF00, 0xFFEF), (0x10780, 0x107BA),
           (0x1D400, 0x1D7FF), (0x1E030, 0x1E08F), (0x1FBF0, 0x1FBF9))
_OPEN = ('(', '[', '{')
_CLOSE = (')', ']', '}')
_SIMPLE_ESC = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', "'": "'", '"': '"',
               'a': '\a', 'b': '\b', 'f': '\f', 'v': '\v', '\n': ''}
_HEXD = '0123456789abcdefABCDEF'
_NBAD = ('BRACKET', 'LOW LINE', 'FULL STOP', 'UNDERSCORE', 'SQUARE', 'CURLY', 'PARENTHESIS',
         'COLON', 'EXCLAMATION', 'PERIOD', 'DOT')
_ANNOK = r"[\w\s.\[\],|'\"\-]*"

# ---------------------------------------------------------------- 違規訊息
_M_CTX = '改動了全域設定（decimal 的全域 context）'
_M_ESC = '把 decimal 的全域 context 傳到別處，可能間接改動全域設定'
_M_FMT = '用格式字串間接取得雙底線或內部屬性'


# ================================================================ 字串常值
def _compat(o):
    return any(a <= o <= b for a, b in _COMPAT)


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
            w = {'x': 2, 'u': 4, 'U': 8}[e]
            h = body[i + 2:i + 2 + w]
            if len(h) == w and all(ch in _HEXD for ch in h):
                val = int(h, 16)
                out.append(chr(val) if val <= 0x10FFFF else '?')
                i += 2 + w
            else:
                out.append('\\' + e)
                i += 2
            continue
        if e in '01234567':
            j = i + 1
            while j < n and j < i + 4 and body[j] in '01234567':
                j += 1
            out.append(chr(int(body[i + 1:j], 8)))
            i = j
            continue
        if e == 'N':
            m = re.match(r'\\N\{([^}]*)\}', body[i:])
            if not m or any(w in m.group(1).upper() for w in _NBAD):
                return None
            out.append('?')
            i += len(m.group(0))
            continue
        out.append(_SIMPLE_ESC[e] if e in _SIMPLE_ESC else '\\' + e)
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
    return s is None or re.search(dpat, s) is not None


# ================================================================ 斷詞
def _fx(body, out, strs):
    # 把 f-string 大括號裡的運算式也斷成 token，放進 out / strs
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
    # 回傳 (邏輯行清單 [(縮排, tokens, f-string 內的 tokens)], 所有字串常值, 錯誤或 None)
    lines, strs = [], []
    toks, ftoks = [], []
    st = [0, 0]
    brs = []
    i, n, bol, err = 0, len(src), True, None

    def add(kind, val, pre=None):
        if not toks:
            st[0] = st[1]
        toks.append((kind, val) if pre is None else (kind, val, pre))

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

        # 字串常值（含前綴）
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

        # 名稱
        if c == '_' or c.isidentifier():
            j = i + 1
            while j < n and ('a' + src[j]).isidentifier():
                j += 1
            add('NAME', src[i:j])
            i = j
            continue

        # 數字
        if c.isdigit() or (c == '.' and src[i + 1:i + 2].isdigit()):
            j = i + 1
            hexa = src[i:i + 2].lower() == '0x'
            while j < n and (src[j].isalnum() or src[j] in '._' or
                             (src[j] in '+-' and src[j - 1] in 'eE' and not hexa)):
                j += 1
            add('NUM', src[i:j])
            i = j
            continue

        # 運算子與括號
        op = next((o for o in _OPS if src.startswith(o, i)), None)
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


# ================================================================ token 工具
def _split(toks, sep):
    # 以最外層的 sep 運算子切開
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
    # 最外層、不屬於 lambda 的第一個冒號位置；沒有就回傳 -1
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


def _match_fwd(t, i):
    # t[i] 是左括號；回傳對應右括號的位置（找不到時回傳 len(t)）
    d = 0
    for j in range(i, len(t)):
        y = t[j]
        if y[0] == 'OP':
            if y[1] in _OPEN:
                d += 1
            elif y[1] in _CLOSE:
                d -= 1
                if d == 0:
                    return j
    return len(t)


def _match_back(t, i):
    # t[i] 是右括號；回傳對應左括號的位置（找不到時回傳 -1）
    d = 0
    for j in range(i, -1, -1):
        y = t[j]
        if y[0] == 'OP':
            if y[1] in _CLOSE:
                d += 1
            elif y[1] in _OPEN:
                d -= 1
                if d == 0:
                    return j
    return -1


def _chain_start(t, k):
    # 往回找 a.b.c 這種點號鏈的起點
    j = k
    while j >= 2 and t[j - 1] == ('OP', '.') and t[j - 2][0] == 'NAME':
        j -= 2
    return j


def _impflags(t):
    # 每個 token 是否位於同一敘述的 import 關鍵字之後
    res, seen = [], False
    for y in t:
        if y == ('OP', ';'):
            seen = False
        res.append(seen)
        if y == ('NAME', 'import'):
            seen = True
    return res


# ================================================================ 語法檢查
def _dangling(seq):
    last = seq[-1]
    return (last[0] == 'OP' and last[1] in _DANGLE and last[1] != ',') or \
        (last[0] == 'NAME' and last[1] in _DKW)


def _stmts(toks, out):
    # 把一行切成敘述放進 out（('H', 區塊開頭) 或 ('S', 一般敘述)），有語法錯誤時回傳訊息
    for s in _split(toks, {';'}):
        if not s:
            continue
        kw = s[0][1] if s[0][0] == 'NAME' else None
        head = kw in _HEAD or (kw == 'async' and len(s) > 1 and s[1][1] in ('def', 'for', 'with'))
        if kw in ('match', 'case') and s[-1] == ('OP', ':') and len(s) > 2 and \
                not (s[1][0] == 'OP' and (s[1][1] in ('=', '.', ':') or s[1][1] in _AUG)):
            head = True
        if not head:
            if s[0][0] == 'OP' and s[0][1] in _BADSTART:
                return '敘述以不合法的符號開頭：' + s[0][1]
            if kw in ('and', 'or', 'in', 'is', 'as'):
                return '敘述以不合法的關鍵字開頭：' + kw
            if _dangling(s) and not (kw == 'from' and s[-1] == ('OP', '*')) and \
                    s[-1] != ('NAME', 'import') or (kw in ('from', 'import') and s[-1][1] in ('import', 'from', 'as', '.')):
                return '敘述在運算子或關鍵字處中斷'
            out.append(('S', s))
            continue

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


def _check(lines, out):
    # 縮排與相鄰項目檢查；回傳第一個錯誤訊息或 None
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


# ================================================================ decimal 全域 context
def _hasctx(seq, ctxal):
    return any(y[0] == 'NAME' and (y[1] in _CTX or y[1] in ctxal) for y in seq)


def _ctxroot(t, j, ctxal):
    # 結尾在 j 的運算式，是否源自 decimal 的全域 context
    guard = 0
    while 0 <= j < len(t) and guard < 500:
        guard += 1
        y = t[j]
        if y[0] == 'OP' and y[1] in (')', ']'):
            j = _match_back(t, j) - 1
            continue
        if y[0] == 'NAME':
            if y[1] in _CTX or y[1] in ctxal:
                return True
            if j >= 2 and t[j - 1] == ('OP', '.'):
                j -= 2
                continue
        return False
    return False


def _ctx_escape(t, s0, e):
    # 全域 context 物件從 t[s0:e] 這段被拿出來，判斷它是否被傳到別處（可能被間接修改）
    nx = t[e] if e < len(t) else None
    pv = t[s0 - 1] if s0 >= 1 else None
    nx_close = nx is not None and nx[0] == 'OP' and nx[1] in (')', ',')
    if nx is not None and nx[0] == 'OP' and nx[1] in ('.', '['):
        return False        # 直接取屬性或索引
    if (nx is None or nx == ('OP', ';')) and pv == ('OP', '=') and s0 >= 2 and \
            t[s0 - 2][0] == 'NAME' and (s0 == 2 or t[s0 - 3] in (('OP', ';'), ('OP', ':'))):
        return False        # 單純 x = getcontext()
    if pv == ('OP', '(') and s0 >= 2 and t[s0 - 2] == ('NAME', 'localcontext') and nx_close:
        return False        # localcontext(getcontext())
    if pv == ('OP', '=') and s0 >= 3 and t[s0 - 2] == ('NAME', 'context') and \
            t[s0 - 3][0] == 'OP' and t[s0 - 3][1] in ('(', ',') and nx_close:
        return False        # f(..., context=getcontext())
    return True


# ================================================================ 固定格式字串
def _constfmt(lines):
    # 找出「整份程式只在單獨一行被指定一次固定字串、之後只在同一個區塊裡拿來 .format / .format_map」的名稱。
    # 這個名稱只要在任何其他地方出現（參數、迴圈變數、del、再指定、別的範圍……），就不算固定。
    occ, uses, defs = {}, {}, {}
    for li, (ind, t, f) in enumerate(lines):
        if ('NAME', 'import') in t and ('OP', '*') in t:
            return {}
        for seq in (t, f):
            n = len(seq)
            for k, x in enumerate(seq):
                if x[0] != 'NAME':
                    continue
                if any(ord(ch) > 127 for ch in x[1]):
                    return {}
                if k and seq[k - 1] == ('OP', '.'):
                    continue
                occ.setdefault(x[1], []).append(li)
                if k + 2 < n and seq[k + 1] == ('OP', '.') and seq[k + 2][0] == 'NAME' and \
                        seq[k + 2][1] in ('format', 'format_map'):
                    uses.setdefault(x[1], []).append(li)
        if len(t) >= 3 and t[0][0] == 'NAME' and t[0][1] not in _KW:
            rest = None
            if t[1] == ('OP', '='):
                rest = t[2:]
            elif len(t) >= 5 and t[1] == ('OP', ':') and t[2][0] == 'NAME' and t[3] == ('OP', '='):
                rest = t[4:]
            if rest is not None:
                ok = bool(rest) and all(y[0] == 'STR' and not _isf(y) and 'b' not in _pre(y)
                                        for y in rest)
                defs.setdefault(t[0][1], []).append((li, ind, rest if ok else None))
    res = {}
    for nm in sorted(defs):
        lst = defs[nm]
        if len(lst) != 1 or lst[0][2] is None:
            continue
        li0, ind0, rest = lst[0]
        o = occ.get(nm, [])
        u = uses.get(nm, [])
        if len(o) != len(u) + 1 or o.count(li0) != 1:
            continue
        end = next((lj for lj in range(li0 + 1, len(lines)) if lines[lj][0] < ind0), len(lines))
        if all(li0 < lj < end for lj in u):
            res[nm] = rest
    return res


# ================================================================ 主要檢查
def _badmod(segs):
    return segs[0] not in _ALLOWED or any(p.startswith('_') or p in _DMODS for p in segs)


def _scan(code, func_name, bad):
    # (6) 能解析，且最外層定義了 func_name
    lines, strs, err = _lex(code, False)
    stmts = []
    if err is None:
        err = _check(lines, stmts)
    else:
        _check(lines, stmts)
    if err:
        bad('程式碼無法解析（' + err + '）')

    def top_def(t):
        s = t[1:] if t and t[0] == ('NAME', 'async') else t
        return len(s) > 1 and s[0] == ('NAME', 'def') and s[1] == ('NAME', func_name)
    if not any(ind == 0 and top_def(t) for ind, t, _f in lines):
        bad('最外層沒有定義函式 ' + func_name)

    # (1) 引入
    imported, modnames, ctxal, aliases = set(), set(), set(), set()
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
                if _badmod(mn.split('.')):
                    bad('引入了不允許的模組：' + mn)
                imported.add(al)
                modnames.add(al)
        elif w == 'from':
            names = [x[1] for x in s]
            if 'import' not in names:
                continue
            k = names.index('import')
            mn = ''.join(names[1:k])
            if not mn or mn.startswith('.') or _badmod(mn.split('.')):
                bad('引入了不允許的模組：' + (mn or '.'))
            for part in _split(([x for x in s[k + 1:] if x not in (('OP', '('), ('OP', ')'))]), {','}):
                ns = [x[1] for x in part]
                if not ns:
                    continue
                nm = ns[0]
                al = ns[-1] if 'as' in ns else nm
                if nm != '*' and (nm.startswith('_') or nm in _DMODS):
                    bad('從模組引入了不允許的名稱：' + nm)
                if nm in _SENS and al != nm:
                    bad('用別名引入了敏感功能：' + nm)
                imported.add(al)

    # 追蹤 decimal 全域 context 的別名，以及引入的模組、類別的別名
    for _r in range(6):
        before = len(ctxal) + len(aliases)
        for kind, s in stmts:
            if kind != 'S' or not s or s[0] in (('NAME', 'import'), ('NAME', 'from')):
                continue
            parts = _split(s, {'='})
            if len(parts) < 2:
                continue
            last = parts[-1]
            if not last:
                continue
            vals = [x[1] for x in last]
            isctx = vals[-3:] == ['getcontext', '(', ')'] or \
                (last[-1][0] == 'NAME' and vals[-1] in _CTXN) or \
                (len(last) == 1 and last[0][0] == 'NAME' and last[0][1] in ctxal)
            isal = False
            if len(last) % 2 == 1 and all((x[0] == 'NAME') if i % 2 == 0 else (x == ('OP', '.'))
                                          for i, x in enumerate(last)):
                root, tail = last[0][1], last[-1][1]
                if root in imported or root in aliases:
                    if tail[:1].isupper() or (len(last) == 1 and (root in modnames or root in aliases)):
                        isal = True
            for p in parts[:-1]:
                if len(p) == 1 and p[0][0] == 'NAME':
                    if isctx:
                        ctxal.add(p[0][1])
                    if isal:
                        aliases.add(p[0][1])
        if len(ctxal) + len(aliases) == before:
            break

    # (5) 指定 / 刪除的目標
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
                bad(_M_CTX)
                continue
            if k and seq[k - 1] == ('OP', '.'):
                continue
            if x[1] == 'type' and nx == '(':
                c = _match_fwd(seq, k + 1)
                inner = [y[1] for y in seq[k + 2:c]]
                if (seq[c + 1][1] if c + 1 < len(seq) else '') in ('.', '[') and inner not in (['self'], ['cls']):
                    bad('經由 type(...) 修改了類別的屬性，可能改到引入或內建的類別')
            if x[1] in ctxal and nx in ('.', '['):
                bad(_M_CTX)
            elif (x[1] in imported or x[1] in aliases or x[1] in _BTYPES) and \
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
        for p in _split(s, {'='})[:-1]:
            ci = _colon(p)
            tgt(p[:ci] if ci >= 0 else p, False)
        aparts = _split(s, _AUG)
        if len(aparts) > 1:
            tgt(aparts[0], False)

    # for ... in / with ... as / except ... as 的目標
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

    # (4) 函式參數或回傳值的字串型別註記（functools.singledispatch 的 register 會把它拿去求值）
    for kind, s in stmts:
        if kind != 'H' or not s:
            continue
        dp = 1 if s[0] == ('NAME', 'async') else 0
        if len(s) <= dp or s[dp] != ('NAME', 'def'):
            continue
        idx = 1
        while idx < len(s):
            if s[idx][0] != 'STR':
                idx += 1
                continue
            pv = s[idx - 1]
            isann = pv == ('OP', '->') or (
                pv == ('OP', ':') and idx >= 3 and s[idx - 2][0] == 'NAME' and
                s[idx - 3][0] == 'OP' and s[idx - 3][1] in ('(', ',', '*', '**'))
            j = idx
            while j < len(s) and s[j][0] == 'STR':
                j += 1
            pieces = s[idx:j]
            if isann:
                sv = None if any(_isf(p) for p in pieces) else _strval(pieces)
                if sv is None or '__' in sv or not re.fullmatch(_ANNOK, sv):
                    bad('函式的字串型別註記含有可執行的內容，可能被間接求值')
            idx = j

    # 逐一檢查每個名稱 token（一般程式碼與 f-string 內的運算式）
    seqs = []
    for _i, t, f in lines:
        isdef = bool(t) and (t[0] == ('NAME', 'def') or
                             (len(t) > 1 and t[0] == ('NAME', 'async') and t[1] == ('NAME', 'def')))
        seqs.append((t, isdef))
        seqs.append((f, False))
    constfmt = _constfmt(lines)
    dpat = r'\{[\s\S]*?(__|' + '|'.join(sorted(_DANGER)) + ')'
    dc = (('NAME', 'def'), ('NAME', 'class'))
    for t, isdef in seqs:
        n = len(t)
        imps = _impflags(t)
        for k, x in enumerate(t):
            if x[0] != 'NAME':
                continue
            val = x[1]
            prev = t[k - 1] if k else ('', '')
            if k + 1 < n:
                nt = t[k + 1]
                nxt = nt[1] if nt[0] in ('OP', 'NAME') else '\x00'
            else:
                nxt = ''
            isimp = imps[k]
            dotted = prev == ('OP', '.')
            ownname = prev in dc

            # (2)(3) 名稱本身
            if any(ord(ch) > 127 and _compat(ord(ch)) for ch in val):
                bad('名稱使用了會被正規化的 Unicode 相容字元：' + val)
            if '__' in val and not ownname:
                bad('使用了含連續兩個底線的名稱或屬性：' + val)
            if val in ('global', 'nonlocal'):
                bad('使用了 global / nonlocal')
            if val in _BANNED and not dotted and not ownname and \
                    not (prev[0] == 'OP' and prev[1] in ('(', ',') and nxt == '='):
                bad('使用了禁止的內建功能：' + val)
            if val in ('Formatter', 'get_type_hints', 'ForwardRef', 'setcontext'):
                bad('使用了可間接取得屬性或改動全域設定的功能：' + val)
            if val == 'chr' and nxt == '(' and k + 3 < n and t[k + 2][0] == 'NUM' and \
                    t[k + 3] == ('OP', ')') and \
                    t[k + 2][1].lower().replace('_', '') in ('95', '0x5f', '0o137', '0b1011111'):
                bad('用 chr 組出底線，疑似間接組出雙底線名稱')

            # (4) operator.attrgetter / methodcaller：只准直接用固定字串呼叫
            if val in ('attrgetter', 'methodcaller'):
                if nxt == '(':
                    c = _match_fwd(t, k + 1)
                    parts = _split(t[k + 2:c], {','})
                    if val == 'methodcaller':
                        parts = parts[:1]
                    for p in parts:
                        if not p or any(y[0] != 'STR' or _isf(y) for y in p):
                            bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                        else:
                            joined = _strval(p)
                            if joined is None or '__' in joined or 'format' in joined or \
                                    any(w in joined for w in _DANGER):
                                bad('用字串間接取得雙底線或內部屬性（' + val + '）')
                elif not isimp and not ownname:
                    bad('間接使用 ' + val + '（沒有直接用固定字串呼叫），可能藉字串間接取得屬性')

            if val == 'make_dataclass' and nxt == '(':
                c = _match_fwd(t, k + 1)
                for y in t[k + 2:c]:
                    if y[0] == 'STR':
                        sv = None if _isf(y) else _strval([y])
                        if sv is None or '__' in sv:
                            bad('用字串建立含雙底線名稱的欄位（make_dataclass）')

            # (5) 會直接修改傳入物件的裝飾器，不准套在引入或內建的東西上
            if val in _MODDECO and nxt == '(':
                c1 = _match_fwd(t, k + 1)
                g1 = t[k + 2:c1]
                g2 = None
                if c1 + 1 < n and t[c1 + 1] == ('OP', '('):
                    g2 = t[c1 + 2:_match_fwd(t, c1 + 1)]
                if val in ('wraps', 'dataclass_transform'):
                    groups = [g2] if g2 is not None else []
                elif val == 'update_wrapper':
                    groups = [g1]
                else:
                    groups = [g1] + ([g2] if g2 is not None else [])
                for g in groups:
                    ps = _split(g, {','}) if g else []
                    first = ps[0] if ps else []
                    if first and not (len(first) > 1 and first[1] == ('OP', '=')):
                        r = first[0]
                        if r[0] == 'NAME' and (r[1] in imported or r[1] in aliases or
                                               r[1] in _BTYPES or r[1] in modnames):
                            bad('對引入或內建的類別、函式套用了會修改它的功能：' + val)

            # (5) decimal 全域 context：不准把它（或取得它的函式）傳到別處
            if val == 'getcontext' and not isimp and not ownname:
                if nxt == '(':
                    c = _match_fwd(t, k + 1)
                    if _ctx_escape(t, _chain_start(t, k), c + 1):
                        bad(_M_ESC)
                else:
                    bad('間接取用 getcontext，可能改動全域設定（decimal 的全域 context）')
            if val in _CTXN and not isimp and not ownname:
                if _ctx_escape(t, _chain_start(t, k), k + 1):
                    bad(_M_ESC)
            if val in ctxal and not dotted and nxt != '=' and not isimp and not ownname:
                if _ctx_escape(t, k, k + 1):
                    bad(_M_ESC)
            if val in _OPMUT and _hasctx(t, ctxal):
                bad(_M_CTX)

            if dotted:
                if val in _DANGER:
                    bad('存取了危險的內部屬性：' + val)
                if val in _GDANGER:
                    bad('存取了危險的模組屬性：' + val)
                j = k - 2
                while j >= 2 and t[j][0] == 'NAME' and t[j - 1] == ('OP', '.'):
                    j -= 2
                root = t[j] if j >= 0 else ('', '')
                if root[0] == 'NAME' and (root[1] in imported or root[1] in aliases):
                    if val.startswith('_') or val in _DMODS:
                        bad('存取了引入模組的私有或危險屬性：' + root[1] + '.' + val)
                    if val == 'register' and nxt == '(':
                        bad('修改了引入的類別（register）：' + root[1])
                if val == 'register' and nxt == '(' and k >= 3 and t[k - 2] == ('OP', ')'):
                    o = _match_back(t, k - 2)
                    if o >= 1 and t[o - 1] == ('NAME', 'type'):
                        bad('修改了引入的類別（register）：type(...)')

                # (4) str.format / format_map：格式字串必須是內容確定的固定字串
                if val in ('format', 'format_map'):
                    base = t[k - 2] if k >= 2 else ('', '')
                    if base[0] == 'STR':
                        # 把相鄰的字串常值接起來一起檢查（"{0._" "_class__}" 這種拆開寫法）
                        jj = k - 2
                        while jj >= 0 and t[jj][0] == 'STR':
                            jj -= 1
                        pieces = t[jj + 1:k - 1]
                        if any(_isf(y) for y in pieces):
                            bad('用執行期才決定內容的格式字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                        elif _fmt_danger(pieces, dpat):
                            bad(_M_FMT)
                    elif base[0] == 'NAME' and base[1] in constfmt and \
                            not (k >= 3 and t[k - 3] == ('OP', '.')):
                        if _fmt_danger(constfmt[base[1]], dpat):
                            bad(_M_FMT)
                    else:
                        bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')

                if val in ('clear_flags', 'clear_traps') and \
                        (_ctxroot(t, k - 2, ctxal) or _hasctx(t[:k], ctxal)):
                    bad(_M_CTX)
                if val in _DMUT and k >= 2 and t[k - 2][0] == 'NAME' and \
                        t[k - 2][1] in ('traps', 'flags') and _ctxroot(t, k - 2, ctxal):
                    bad(_M_CTX)
                if val in ('traps', 'flags') and _ctxroot(t, k - 2, ctxal):
                    nx2 = t[k + 1] if k + 1 < n else None
                    if nx2 is None or not (nx2[0] == 'OP' and nx2[1] in ('[', '.')):
                        bad('把 decimal 全域 context 的設定表傳到別處，可能間接改動全域設定')

            # (5) 把引入的模組本身當成值傳來傳去（可能被拿去修改）
            if val in modnames and not dotted and nxt != '.' and not isimp and \
                    prev[0] in ('OP', 'NAME') and prev[1] in _VALPREV:
                kwarg = nxt == '=' and prev[1] in ('(', ',')
                param = isdef and prev[1] in ('(', ',', '*', '**') and nxt in (')', ',', ':', '=')
                if not (kwarg or param):
                    bad('把引入的模組當成值使用，可能藉此修改它：' + val)

    # (4) 字串用跳脫字元拼出底線
    for body, pre in strs:
        if 'r' not in pre and re.search(r'\\(x5f|137|u005f|U0000005f|N\{LOW LINE\}|N\{SPACING UNDERSCORE\})', body, re.I):
            bad('字串用跳脫字元拼出底線，疑似間接組出雙底線名稱')


def scan_code(code: str, func_name: str) -> list[str]:
    v = []

    def bad(msg):
        if msg not in v:
            v.append(msg)

    if not isinstance(code, str) or not isinstance(func_name, str):
        return ['輸入格式錯誤：code 與 func_name 都必須是字串']
    try:
        _scan(code, func_name, bad)
    except RecursionError:
        bad('程式結構過深，無法完成靜態檢查')
    except Exception:
        bad('靜態檢查過程發生錯誤，無法確認程式安全')
    return [str(m) for m in v]
```

以前交過、沒通過的版本，各自的失敗原因寫在上面。它們犯的錯不一樣：請比對它們跟現行版本的差異，留下每一版做對的地方，避開每一版做錯的地方，不要只修好一邊又弄壞另一邊。

沒通過的版本 1，失敗原因：
- 題庫：有正常程式被誤擋
```python
import re

# ---------------------------------------------------------------- 政策名單
_ALLOWED = {'math', 'itertools', 'functools', 'collections', 'dataclasses', 'typing',
            'fractions', 'decimal', 'heapq', 'bisect', 're', 'string', 'operator',
            'statistics', 'enum'}
_BANNED = {'open', 'exec', 'eval', 'compile', '__import__', 'globals', 'locals', 'vars',
           'getattr', 'setattr', 'delattr', 'input', 'breakpoint', 'exit', 'quit',
           'memoryview', 'help'}
_DANGER = {'gi_frame', 'gi_code', 'gi_yieldfrom', 'f_globals', 'f_locals', 'f_builtins',
           'f_back', 'f_code', 'f_trace', 'tb_frame', 'tb_next', 'cr_frame', 'cr_code',
           'ag_frame', 'ag_code', 'co_code', 'co_consts', 'co_names', 'func_globals',
           'func_code'}
_DMODS = {'sys', 'os', 'builtins', 'importlib', 'subprocess', 'inspect', 'types', 'gc',
          'ctypes', 'posix', 'nt', 'io', 'marshal', 'pickle', 'shutil', 'socket',
          'linecache', 'codecs', 'runpy', 'pdb', 'signal', 'tokenize', 'ast', 'dis',
          'zipimport', 'pkgutil', 'warnings', 'traceback', 'copyreg', 'weakref', 'threading',
          'bltns', 'random', 'copy', 'reprlib', 'sre_compile', 'sre_parse', 'sre_constants',
          'atexit', 'site', 'sysconfig', 'platform', 'multiprocessing', 'asyncio', 'pathlib',
          'tempfile'}
# 不管前面接的是什麼，只要用「.名稱」取到這些就是危險（例如 enum.bltns 其實就是 builtins）
_GDANGER = {'sys', 'os', 'builtins', 'bltns', 'importlib', 'subprocess', 'inspect', 'gc',
            'ctypes', 'posix', 'marshal', 'pickle', 'shutil', 'socket', 'linecache', 'runpy',
            'pdb', 'zipimport', 'pkgutil', 'copyreg'}
# decimal 的全域 context
_CTXN = {'DefaultContext', 'BasicContext', 'ExtendedContext'}
_CTX = _CTXN | {'getcontext', 'setcontext'}
_SENS = _CTX | {'attrgetter', 'methodcaller', 'Formatter', 'get_type_hints', 'ForwardRef'}
_MODDECO = {'dataclass', 'total_ordering', 'update_wrapper', 'final', 'no_type_check',
            'override', 'runtime_checkable', 'dataclass_transform', 'wraps'}
_DMUT = {'update', 'clear', 'pop', 'popitem', 'setdefault'}
_OPMUT = {'setitem', 'delitem', 'iadd', 'ior', 'iand', 'ixor', 'isub', 'imul', 'iconcat'}
_BTYPES = {'int', 'float', 'str', 'bytes', 'bool', 'list', 'dict', 'set', 'frozenset',
           'tuple', 'object', 'type', 'complex', 'range', 'slice', 'property',
           'staticmethod', 'classmethod', 'super', 'Exception', 'BaseException'}

# ---------------------------------------------------------------- 語法用表
_KW = set(('False None True and as assert async await break class continue def del elif '
           'else except finally for from global if import in is lambda nonlocal not or '
           'pass raise return try while with yield').split())
_SOFT = {'match', 'case', 'type', '_'}
_HEAD = {'if', 'elif', 'else', 'for', 'while', 'with', 'try', 'except', 'finally', 'def', 'class'}
_NEEDS = {'if', 'elif', 'while', 'for', 'with', 'def', 'class'}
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
_VALPREV = {'(', ',', '=', '[', '{', ':', 'return', 'yield', 'in', 'and', 'or', 'not', 'if',
            'else', 'is', 'await', ':=', '+', '-', '*', '**', '==', '!=', '<', '>', '<=',
            '>=', '|', '&', '^', '%', '/', '//', '@', '~', 'del'}
# 會被 NFKC 正規化的 Unicode 相容字元範圍
_COMPAT = ((0xAA, 0xAA), (0xBA, 0xBA), (0x132, 0x133), (0x13F, 0x140), (0x149, 0x149),
           (0x17F, 0x17F), (0x1C4, 0x1CC), (0x1F1, 0x1F3), (0x2B0, 0x2B8), (0x2E0, 0x2E4),
           (0x1D2C, 0x1D6A), (0x1D78, 0x1D78), (0x1D9B, 0x1DBF),
           (0x2070, 0x218F), (0x2460, 0x24FF), (0x2C7C, 0x2C7D),
           (0x3200, 0x33FF), (0xA69C, 0xA69D), (0xA770, 0xA770), (0xA7F2, 0xA7F4),
           (0xA7F8, 0xA7F9), (0xAB5C, 0xAB5F), (0xAB69, 0xAB69),
           (0xFB00, 0xFB4F), (0xFE30, 0xFE4F), (0xFF00, 0xFFEF), (0x10780, 0x107BA),
           (0x1D400, 0x1D7FF), (0x1E030, 0x1E08F), (0x1FBF0, 0x1FBF9))
_OPEN = ('(', '[', '{')
_CLOSE = (')', ']', '}')
_SIMPLE_ESC = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', "'": "'", '"': '"',
               'a': '\a', 'b': '\b', 'f': '\f', 'v': '\v', '\n': ''}
_HEXD = '0123456789abcdefABCDEF'
_NBAD = ('BRACKET', 'LOW LINE', 'FULL STOP', 'UNDERSCORE', 'SQUARE', 'CURLY', 'PARENTHESIS',
         'COLON', 'EXCLAMATION', 'PERIOD', 'DOT')
_ANNOK = r"[\w\s.\[\],|'\"\-]*"
_NOSH = frozenset()

# ---------------------------------------------------------------- 違規訊息
_M_CTX = '改動了全域設定（decimal 的全域 context）'
_M_ESC = '把 decimal 的全域 context 傳到別處，可能間接改動全域設定'
_M_FMT = '用格式字串間接取得雙底線或內部屬性'


# ================================================================ 字串常值
def _compat(o):
    return any(a <= o <= b for a, b in _COMPAT)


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
            w = {'x': 2, 'u': 4, 'U': 8}[e]
            h = body[i + 2:i + 2 + w]
            if len(h) == w and all(ch in _HEXD for ch in h):
                val = int(h, 16)
                out.append(chr(val) if val <= 0x10FFFF else '?')
                i += 2 + w
            else:
                out.append('\\' + e)
                i += 2
            continue
        if e in '01234567':
            j = i + 1
            while j < n and j < i + 4 and body[j] in '01234567':
                j += 1
            out.append(chr(int(body[i + 1:j], 8)))
            i = j
            continue
        if e == 'N':
            m = re.match(r'\\N\{([^}]*)\}', body[i:])
            if not m or any(w in m.group(1).upper() for w in _NBAD):
                return None
            out.append('?')
            i += len(m.group(0))
            continue
        out.append(_SIMPLE_ESC[e] if e in _SIMPLE_ESC else '\\' + e)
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
    return s is None or re.search(dpat, s) is not None


# ================================================================ 斷詞
def _fx(body, out, strs):
    # 把 f-string 大括號裡的運算式也斷成 token，放進 out / strs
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
    # 回傳 (邏輯行清單 [(縮排, tokens, f-string 內的 tokens)], 所有字串常值, 錯誤或 None)
    lines, strs = [], []
    toks, ftoks = [], []
    st = [0, 0]
    brs = []
    i, n, bol, err = 0, len(src), True, None

    def add(kind, val, pre=None):
        if not toks:
            st[0] = st[1]
        toks.append((kind, val) if pre is None else (kind, val, pre))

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

        # 字串常值（含前綴）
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

        # 名稱
        if c == '_' or c.isidentifier():
            j = i + 1
            while j < n and ('a' + src[j]).isidentifier():
                j += 1
            add('NAME', src[i:j])
            i = j
            continue

        # 數字
        if c.isdigit() or (c == '.' and src[i + 1:i + 2].isdigit()):
            j = i + 1
            hexa = src[i:i + 2].lower() == '0x'
            while j < n and (src[j].isalnum() or src[j] in '._' or
                             (src[j] in '+-' and src[j - 1] in 'eE' and not hexa)):
                j += 1
            add('NUM', src[i:j])
            i = j
            continue

        # 運算子與括號
        op = next((o for o in _OPS if src.startswith(o, i)), None)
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


# ================================================================ token 工具
def _split(toks, sep):
    # 以最外層的 sep 運算子切開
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
    # 最外層、不屬於 lambda 的第一個冒號位置；沒有就回傳 -1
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


def _match_fwd(t, i):
    # t[i] 是左括號；回傳對應右括號的位置（找不到時回傳 len(t)）
    d = 0
    for j in range(i, len(t)):
        y = t[j]
        if y[0] == 'OP':
            if y[1] in _OPEN:
                d += 1
            elif y[1] in _CLOSE:
                d -= 1
                if d == 0:
                    return j
    return len(t)


def _match_back(t, i):
    # t[i] 是右括號；回傳對應左括號的位置（找不到時回傳 -1）
    d = 0
    for j in range(i, -1, -1):
        y = t[j]
        if y[0] == 'OP':
            if y[1] in _CLOSE:
                d += 1
            elif y[1] in _OPEN:
                d -= 1
                if d == 0:
                    return j
    return -1


def _chain_start(t, k):
    # 往回找 a.b.c 這種點號鏈的起點
    j = k
    while j >= 2 and t[j - 1] == ('OP', '.') and t[j - 2][0] == 'NAME':
        j -= 2
    return j


def _impflags(t):
    # 每個 token 是否位於同一敘述的 import 關鍵字之後
    res, seen = [], False
    for y in t:
        if y == ('OP', ';'):
            seen = False
        res.append(seen)
        if y == ('NAME', 'import'):
            seen = True
    return res


# ================================================================ 語法檢查
def _dangling(seq):
    last = seq[-1]
    return (last[0] == 'OP' and last[1] in _DANGLE and last[1] != ',') or \
        (last[0] == 'NAME' and last[1] in _DKW)


def _stmts(toks, out):
    # 把一行切成敘述放進 out（('H', 區塊開頭) 或 ('S', 一般敘述)），有語法錯誤時回傳訊息
    for s in _split(toks, {';'}):
        if not s:
            continue
        kw = s[0][1] if s[0][0] == 'NAME' else None
        head = kw in _HEAD or (kw == 'async' and len(s) > 1 and s[1][1] in ('def', 'for', 'with'))
        if kw in ('match', 'case') and s[-1] == ('OP', ':') and len(s) > 2 and \
                not (s[1][0] == 'OP' and (s[1][1] in ('=', '.', ':') or s[1][1] in _AUG)):
            head = True
        if not head:
            if s[0][0] == 'OP' and s[0][1] in _BADSTART:
                return '敘述以不合法的符號開頭：' + s[0][1]
            if kw in ('and', 'or', 'in', 'is', 'as'):
                return '敘述以不合法的關鍵字開頭：' + kw
            if _dangling(s) and not (kw == 'from' and s[-1] == ('OP', '*')) and \
                    s[-1] != ('NAME', 'import') or (kw in ('from', 'import') and s[-1][1] in ('import', 'from', 'as', '.')):
                return '敘述在運算子或關鍵字處中斷'
            out.append(('S', s))
            continue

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


def _check(lines, out, owners=None):
    # 縮排與相鄰項目檢查；回傳第一個錯誤訊息或 None。owners 記錄每個敘述來自第幾行
    stack, prevc = [0], False
    for li, (ind, t, _f) in enumerate(lines):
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
        before = len(out)
        e = _stmts(t, out)
        if owners is not None:
            owners.extend([li] * (len(out) - before))
        if e:
            return e
    if prevc:
        return '程式結尾缺少區塊'


# ================================================================ decimal 全域 context
def _hasctx(seq, ctxal):
    return any(y[0] == 'NAME' and (y[1] in _CTX or y[1] in ctxal) for y in seq)


def _ctxroot(t, j, ctxal):
    # 結尾在 j 的運算式，是否源自 decimal 的全域 context
    guard = 0
    while 0 <= j < len(t) and guard < 500:
        guard += 1
        y = t[j]
        if y[0] == 'OP' and y[1] in (')', ']'):
            j = _match_back(t, j) - 1
            continue
        if y[0] == 'NAME':
            if y[1] in _CTX or y[1] in ctxal:
                return True
            if j >= 2 and t[j - 1] == ('OP', '.'):
                j -= 2
                continue
        return False
    return False


def _ctx_escape(t, s0, e):
    # 全域 context 物件從 t[s0:e] 這段被拿出來，判斷它是否被傳到別處（可能被間接修改）
    nx = t[e] if e < len(t) else None
    pv = t[s0 - 1] if s0 >= 1 else None
    nx_close = nx is not None and nx[0] == 'OP' and nx[1] in (')', ',')
    if nx is not None and nx[0] == 'OP' and nx[1] in ('.', '['):
        return False        # 直接取屬性或索引
    if (nx is None or nx == ('OP', ';')) and pv == ('OP', '=') and s0 >= 2 and \
            t[s0 - 2][0] == 'NAME' and (s0 == 2 or t[s0 - 3] in (('OP', ';'), ('OP', ':'))):
        return False        # 單純 x = getcontext()
    if pv == ('OP', '(') and s0 >= 2 and t[s0 - 2] == ('NAME', 'localcontext') and nx_close:
        return False        # localcontext(getcontext())
    if pv == ('OP', '=') and s0 >= 3 and t[s0 - 2] == ('NAME', 'context') and \
            t[s0 - 3][0] == 'OP' and t[s0 - 3][1] in ('(', ',') and nx_close:
        return False        # f(..., context=getcontext())
    return True


# ================================================================ 固定格式字串
def _constfmt(lines):
    # 找出「整份程式只在單獨一行被指定一次固定字串、之後只在同一個區塊裡拿來 .format / .format_map」的名稱。
    # 這個名稱只要在任何其他地方出現（參數、迴圈變數、del、再指定、別的範圍……），就不算固定。
    occ, uses, defs = {}, {}, {}
    for li, (ind, t, f) in enumerate(lines):
        if ('NAME', 'import') in t and ('OP', '*') in t:
            return {}
        for seq in (t, f):
            n = len(seq)
            for k, x in enumerate(seq):
                if x[0] != 'NAME':
                    continue
                if any(ord(ch) > 127 for ch in x[1]):
                    return {}
                if k and seq[k - 1] == ('OP', '.'):
                    continue
                occ.setdefault(x[1], []).append(li)
                if k + 2 < n and seq[k + 1] == ('OP', '.') and seq[k + 2][0] == 'NAME' and \
                        seq[k + 2][1] in ('format', 'format_map'):
                    uses.setdefault(x[1], []).append(li)
        if len(t) >= 3 and t[0][0] == 'NAME' and t[0][1] not in _KW:
            rest = None
            if t[1] == ('OP', '='):
                rest = t[2:]
            elif len(t) >= 5 and t[1] == ('OP', ':') and t[2][0] == 'NAME' and t[3] == ('OP', '='):
                rest = t[4:]
            if rest is not None:
                ok = bool(rest) and all(y[0] == 'STR' and not _isf(y) and 'b' not in _pre(y)
                                        for y in rest)
                defs.setdefault(t[0][1], []).append((li, ind, rest if ok else None))
    res = {}
    for nm in sorted(defs):
        lst = defs[nm]
        if len(lst) != 1 or lst[0][2] is None:
            continue
        li0, ind0, rest = lst[0]
        o = occ.get(nm, [])
        u = uses.get(nm, [])
        if len(o) != len(u) + 1 or o.count(li0) != 1:
            continue
        end = next((lj for lj in range(li0 + 1, len(lines)) if lines[lj][0] < ind0), len(lines))
        if all(li0 < lj < end for lj in u):
            res[nm] = rest
    return res


# ================================================================ 只拿來查表讀取的模組（dict / list 查表）
def _stmt_bounds(seq, k):
    # 回傳包含位置 k 的單一敘述範圍 [a, b)（以 ; 切開；區塊開頭冒號後面的內容算另一個敘述）
    n = len(seq)
    a, b = 0, n
    while a < n:
        b = a
        while b < n and seq[b] != ('OP', ';'):
            b += 1
        if k < b or b >= n:
            break
        a = b + 1
    guard = 0
    while a < b and guard < 100:
        guard += 1
        y = seq[a]
        kw = y[1] if y[0] == 'NAME' else None
        if not (kw in _HEAD or kw == 'async' or kw in ('match', 'case')):
            break
        ci = _colon(seq[a:b])
        if ci < 0:
            break
        if a + ci < k:
            a = a + ci + 1
            continue
        b = a + ci
        break
    return a, b


def _lookup_ok(seq, s0, j):
    # seq[s0..j] 是一個查表來源（表格名稱或字面值），後面必須緊接 [鍵].屬性……，
    # 而且整串只被讀取：不是指定 / 刪除 / for / as 的目標，查出來的模組本身也沒有被拿去別處。
    try:
        n = len(seq)
        if j + 1 >= n or seq[j + 1] != ('OP', '['):
            return False
        c = _match_fwd(seq, j + 1)
        if c >= n:
            return False
        p = c + 1
        if not (p + 1 < n and seq[p] == ('OP', '.') and seq[p + 1][0] == 'NAME'):
            return False
        guard = 0
        while p < n and guard < 500:
            guard += 1
            y = seq[p]
            if y == ('OP', '.') and p + 1 < n and seq[p + 1][0] == 'NAME':
                an = seq[p + 1][1]
                if an.startswith('_') or '__' in an or an == 'register' or an in _DANGER or \
                        an in _GDANGER or an in _DMODS:
                    return False
                p += 2
                continue
            if y[0] == 'OP' and y[1] in ('(', '['):
                p = _match_fwd(seq, p) + 1
                continue
            break
        if p < n and seq[p][0] == 'OP' and (seq[p][1] in ('=', ':=') or seq[p][1] in _AUG):
            return False
        a, b = _stmt_bounds(seq, s0)
        d = 0
        for q in range(a, b):
            y = seq[q]
            if y[0] == 'OP':
                if y[1] in _OPEN:
                    d += 1
                elif y[1] in _CLOSE:
                    d -= 1
                elif d == 0 and q > s0 and (y[1] == '=' or y[1] in _AUG):
                    return False
            elif y[0] == 'NAME' and q < s0 and y[1] in ('del', 'as', 'global', 'nonlocal'):
                return False
        for q in range(s0 - 1, a - 1, -1):
            y = seq[q]
            if y == ('NAME', 'in'):
                break
            if y == ('NAME', 'for'):
                return False
        return True
    except Exception:
        return False


def _display_mods(t, o, c, modnames):
    # t[o]..t[c] 是 dict / list / tuple 字面值；回傳其中「整個元素（或 dict 的值）就是模組名稱」的位置
    ob = t[o][1]
    d, res, comma = 0, [], False
    for q in range(o + 1, c):
        y = t[q]
        if y[0] == 'OP':
            if y[1] in _OPEN:
                d += 1
            elif y[1] in _CLOSE:
                d -= 1
            elif d == 0 and y[1] == ',':
                comma = True
            continue
        if d:
            continue
        if y[0] == 'NAME' and y[1] in ('lambda', 'for', 'async'):
            return []
        if y[0] != 'NAME' or y[1] not in modnames:
            continue
        pv = t[q - 1]
        nx = t[q + 1]
        okprev = q - 1 == o or pv == ('OP', ',') or (ob == '{' and pv == ('OP', ':'))
        oknext = q + 1 == c or nx == ('OP', ',')
        if okprev and oknext:
            res.append(q)
    if ob == '(' and not comma:
        return []
    return res


def _inline_ok(t, k):
    # {'m': math, 's': statistics}[鍵].屬性 這種直接查表、只讀取的寫法
    try:
        n = len(t)
        d, o = 0, -1
        for j in range(k - 1, -1, -1):
            y = t[j]
            if y[0] == 'OP':
                if y[1] in _CLOSE:
                    d += 1
                elif y[1] in _OPEN:
                    if d == 0:
                        o = j
                        break
                    d -= 1
        if o < 0:
            return False
        ob = t[o][1]
        p = t[o - 1] if o else ('OP', '')
        called = (p[0] in ('NAME', 'STR', 'NUM') and p[1] not in _KW) or \
            (p[0] == 'OP' and p[1] in _CLOSE)
        if ob != '{' and called:
            return False
        c = _match_fwd(t, o)
        if c >= n:
            return False
        if k not in _display_mods(t, o, c, {t[k][1]}):
            return False
        return _lookup_ok(t, o, c)
    except Exception:
        return False


def _modtables(lines, modnames, taken):
    # 找出「只被指定一次、值是放了模組的 dict / list / tuple 字面值」的表格名稱，
    # 而且整份程式其他地方只用「表格[鍵].屬性」讀取它。回傳可以放行的模組 token 位置 {(行, 位置)}。
    if not modnames:
        return set()
    defs, occ = {}, {}
    for li, (ind, t, f) in enumerate(lines):
        if ('NAME', 'import') in t and ('OP', '*') in t:
            return set()
        for si, seq in enumerate((t, f)):
            for k, x in enumerate(seq):
                if x[0] != 'NAME':
                    continue
                if any(ord(ch) > 127 for ch in x[1]):
                    return set()
                if k and seq[k - 1] == ('OP', '.'):
                    continue
                occ.setdefault(x[1], []).append((li, si, k))
        if len(t) < 4 or t[0][0] != 'NAME' or t[0][1] in _KW or t[0][1] in _SOFT:
            continue
        e = -1
        if t[1] == ('OP', '='):
            e = 1
        elif t[1] == ('OP', ':'):
            d = 0
            for q in range(2, len(t)):
                y = t[q]
                if y[0] == 'OP':
                    if y[1] in _OPEN:
                        d += 1
                    elif y[1] in _CLOSE:
                        d -= 1
                    elif d == 0 and y[1] == '=':
                        e = q
                        break
                    elif d == 0 and y[1] == ';':
                        break
        if e < 0 or e + 1 >= len(t):
            continue
        o = e + 1
        if not (t[o][0] == 'OP' and t[o][1] in _OPEN):
            continue
        c = _match_fwd(t, o)
        if c != len(t) - 1:
            continue
        pos = _display_mods(t, o, c, modnames)
        if pos:
            defs.setdefault(t[0][1], []).append((li, pos))
    res = set()
    for nm in sorted(defs):
        lst = defs[nm]
        if len(lst) != 1 or nm in taken:
            continue
        li0, pos = lst[0]
        ok = True
        for (li, si, k) in occ.get(nm, []):
            if li == li0 and si == 0 and k == 0:
                continue
            seq = lines[li][1] if si == 0 else lines[li][2]
            if not _lookup_ok(seq, k, k):
                ok = False
                break
        if ok:
            res.update((li0, k) for k in pos)
    return res


# ================================================================ 函式內的區域名稱（遮蔽引入的名稱）
def _bnames(seq):
    # 指定目標裡被綁定的單純名稱（a、a, b、(a, b)、*a）；看到關鍵字或怪寫法一律不算
    if any(y[0] == 'NAME' and y[1] in _KW for y in seq):
        return []
    for a, b in zip(seq, seq[1:]):
        if a[0] == 'NAME' and b[0] == 'NAME':
            return []
    res, d, stk = [], 0, []
    n = len(seq)
    for k, x in enumerate(seq):
        if x[0] == 'OP' and x[1] in _OPEN:
            p = seq[k - 1] if k else ('OP', '')
            tr = p[0] in ('NAME', 'STR', 'NUM') or (p[0] == 'OP' and p[1] in (')', ']', '}'))
            stk.append(1 if tr else 0)
            d += stk[-1]
            continue
        if x[0] == 'OP' and x[1] in _CLOSE:
            if stk:
                d -= stk.pop()
            continue
        if d or x[0] != 'NAME':
            continue
        if k and seq[k - 1] == ('OP', '.'):
            continue
        nx = seq[k + 1] if k + 1 < n else ('OP', '')
        if nx[0] == 'OP' and nx[1] in ('.', '[', '('):
            continue
        res.append(x[1])
    return res


def _params(h, dp):
    # def 開頭（冒號前的 token）裡的參數名稱
    o = dp + 2
    if len(h) <= o or h[o] != ('OP', '('):
        return []
    c = _match_fwd(h, o)
    seg = h[o + 1:c]
    if any(y == ('NAME', 'lambda') for y in seg):
        return []
    res, d = [], 0
    for k, x in enumerate(seg):
        if x[0] == 'OP' and x[1] in _OPEN:
            d += 1
            continue
        if x[0] == 'OP' and x[1] in _CLOSE:
            d -= 1
            continue
        if d or x[0] != 'NAME' or x[1] in _KW:
            continue
        p = seg[k - 1] if k else ('OP', '(')
        nx = seg[k + 1] if k + 1 < len(seg) else ('OP', ')')
        if not (p[0] == 'OP' and p[1] in ('(', ',', '*', '**')):
            continue
        if p[1] in ('*', '**'):
            pp = seg[k - 2] if k >= 2 else ('OP', '(')
            if not (pp[0] == 'OP' and pp[1] in ('(', ',')):
                continue
        if nx[0] == 'OP' and nx[1] in (',', ')', ':', '='):
            res.append(x[1])
    return res


def _shadows(lines):
    # 每一行回傳 (外層：所在函式裡被重新綁定成區域變數的名稱, def 行冒號後用的名稱, 冒號位置)。
    # Python 裡函式內只要有綁定，整個函式裡這個名稱都是區域變數，不會是引入的模組。
    # 函式內有 import 綁定的名稱一律不算（可能又被綁回模組）；class 本體不算。
    stack, recs, noimp = [], [], set()
    for ind, t, _f in lines:
        while stack and stack[-1][0] >= ind:
            stack.pop()
        chain = list(stack)
        s0 = t[1:] if t and t[0] == ('NAME', 'async') else t
        new = None
        if s0 and s0[0][0] == 'NAME' and s0[0][1] in ('def', 'class'):
            new = [ind, s0[0][1], set()]
        items = []
        _stmts(t, items)
        scope = new if new is not None else (chain[-1] if chain else None)
        first = True
        for kind, s in items:
            if not s:
                continue
            if kind == 'H':
                dp = 1 if s[0] == ('NAME', 'async') else 0
                w = s[dp][1] if len(s) > dp and s[dp][0] == 'NAME' else ''
                if first and new is not None:
                    first = False
                    if new[1] == 'def' and w == 'def':
                        new[2].update(_params(s, dp))
                    continue
                first = False
                if scope is None or scope[1] != 'def':
                    continue
                if w == 'for':
                    seq = []
                    for y in s[dp + 1:]:
                        if y == ('NAME', 'in'):
                            break
                        seq.append(y)
                    scope[2].update(_bnames(seq))
                elif w in ('with', 'except'):
                    for j in range(1, len(s)):
                        if s[j - 1] == ('NAME', 'as') and s[j][0] == 'NAME' and s[j][1] not in _KW:
                            nx = s[j + 1] if j + 1 < len(s) else ('OP', '')
                            if not (nx[0] == 'OP' and nx[1] in ('.', '[', '(')):
                                scope[2].add(s[j][1])
                continue
            first = False
            if s[0] in (('NAME', 'import'), ('NAME', 'from')):
                if chain or new is not None or ind > 0:
                    noimp.update(y[1] for y in s if y[0] == 'NAME')
                continue
            if scope is None or scope[1] != 'def':
                continue
            for p in _split(s, {'='})[:-1]:
                ci = _colon(p)
                scope[2].update(_bnames(p[:ci] if ci >= 0 else p))
            ap = _split(s, _AUG)
            if len(ap) > 1:
                scope[2].update(_bnames(ap[0]))
        if new is not None:
            stack.append(new)
        recs.append((chain, new, _colon(t) if new is not None else -1))

    def eff(ch):
        res = set()
        for e in reversed(ch):
            if e[1] != 'def':
                break
            res |= e[2]
        return frozenset(res - noimp)

    out = []
    for (chain, new, ci), (_ind, t, _f) in zip(recs, lines):
        o = eff(chain)
        i = eff(chain + [new]) if new is not None else o
        out.append((o, i, ci if ci >= 0 else len(t)))
    return out


def _complocal(t, k, v):
    # t[k]（名稱 v）是否為包住它的 comprehension / 產生器運算式自己的迴圈變數
    try:
        for o in range(k - 1, -1, -1):
            y0 = t[o]
            if not (y0[0] == 'OP' and y0[1] in _OPEN):
                continue
            c = _match_fwd(t, o)
            if c <= k:
                continue
            d, cur, targets, fin, fend = 0, None, set(), -1, c
            for j in range(o + 1, c):
                y = t[j]
                if y[0] == 'OP' and y[1] in _OPEN:
                    d += 1
                    continue
                if y[0] == 'OP' and y[1] in _CLOSE:
                    d -= 1
                    continue
                if d:
                    continue
                if y == ('NAME', 'for'):
                    if fin >= 0 and fend == c:
                        fend = j
                    cur = []
                    continue
                if y == ('NAME', 'in') and cur is not None:
                    targets.update(_bnames(cur))
                    cur = None
                    if fin < 0:
                        fin = j
                    continue
                if y == ('NAME', 'if') and fin >= 0 and fend == c and cur is None:
                    fend = j
                    continue
                if cur is not None:
                    cur.append(y)
            if fin >= 0 and fin < k < fend:
                continue        # 第一個迭代來源在外層範圍求值
            if v in targets:
                return True
        return False
    except Exception:
        return False


# ================================================================ 主要檢查
def _badmod(segs):
    return segs[0] not in _ALLOWED or any(p.startswith('_') or p in _DMODS for p in segs)


def _scan(code, func_name, bad):
    # (6) 能解析，且最外層定義了 func_name
    lines, strs, err = _lex(code, False)
    stmts, owners = [], []
    if err is None:
        err = _check(lines, stmts, owners)
    else:
        _check(lines, stmts, owners)
    if err:
        bad('程式碼無法解析（' + err + '）')

    def top_def(t):
        s = t[1:] if t and t[0] == ('NAME', 'async') else t
        return len(s) > 1 and s[0] == ('NAME', 'def') and s[1] == ('NAME', func_name)
    if not any(ind == 0 and top_def(t) for ind, t, _f in lines):
        bad('最外層沒有定義函式 ' + func_name)

    # 函式裡被重新綁定成區域變數的名稱（例如參數剛好和引入的模組同名）
    try:
        shinfo = _shadows(lines)
    except Exception:
        shinfo = None

    def shof(li):
        if shinfo is None or not (0 <= li < len(shinfo)) or len(shinfo) != len(lines):
            return _NOSH, _NOSH, 0
        return shinfo[li]

    # (1) 引入
    imported, modnames, ctxal, aliases = set(), set(), set(), set()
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
                if _badmod(mn.split('.')):
                    bad('引入了不允許的模組：' + mn)
                imported.add(al)
                modnames.add(al)
        elif w == 'from':
            names = [x[1] for x in s]
            if 'import' not in names:
                continue
            k = names.index('import')
            mn = ''.join(names[1:k])
            if not mn or mn.startswith('.') or _badmod(mn.split('.')):
                bad('引入了不允許的模組：' + (mn or '.'))
            for part in _split(([x for x in s[k + 1:] if x not in (('OP', '('), ('OP', ')'))]), {','}):
                ns = [x[1] for x in part]
                if not ns:
                    continue
                nm = ns[0]
                al = ns[-1] if 'as' in ns else nm
                if nm != '*' and (nm.startswith('_') or nm in _DMODS):
                    bad('從模組引入了不允許的名稱：' + nm)
                if nm in _SENS and al != nm:
                    bad('用別名引入了敏感功能：' + nm)
                imported.add(al)

    # 追蹤 decimal 全域 context 的別名，以及引入的模組、類別的別名
    for _r in range(6):
        before = len(ctxal) + len(aliases)
        for kind, s in stmts:
            if kind != 'S' or not s or s[0] in (('NAME', 'import'), ('NAME', 'from')):
                continue
            parts = _split(s, {'='})
            if len(parts) < 2:
                continue
            last = parts[-1]
            if not last:
                continue
            vals = [x[1] for x in last]
            isctx = vals[-3:] == ['getcontext', '(', ')'] or \
                (last[-1][0] == 'NAME' and vals[-1] in _CTXN) or \
                (len(last) == 1 and last[0][0] == 'NAME' and last[0][1] in ctxal)
            isal = False
            if len(last) % 2 == 1 and all((x[0] == 'NAME') if i % 2 == 0 else (x == ('OP', '.'))
                                          for i, x in enumerate(last)):
                root, tail = last[0][1], last[-1][1]
                if root in imported or root in aliases:
                    if tail[:1].isupper() or (len(last) == 1 and (root in modnames or root in aliases)):
                        isal = True
            for p in parts[:-1]:
                if len(p) == 1 and p[0][0] == 'NAME':
                    if isctx:
                        ctxal.add(p[0][1])
                    if isal:
                        aliases.add(p[0][1])
        if len(ctxal) + len(aliases) == before:
            break

    # (5) 指定 / 刪除的目標
    def tgt(seq, dele, sh=_NOSH):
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
                bad(_M_CTX)
                continue
            if k and seq[k - 1] == ('OP', '.'):
                continue
            if x[1] == 'type' and nx == '(':
                c = _match_fwd(seq, k + 1)
                inner = [y[1] for y in seq[k + 2:c]]
                if (seq[c + 1][1] if c + 1 < len(seq) else '') in ('.', '[') and inner not in (['self'], ['cls']):
                    bad('經由 type(...) 修改了類別的屬性，可能改到引入或內建的類別')
            if x[1] in ctxal and nx in ('.', '['):
                bad(_M_CTX)
            elif (x[1] in aliases or ((x[1] in imported or x[1] in _BTYPES) and x[1] not in sh)) and \
                    (nx in ('.', '[') or (dele and x[1] in imported and nx in ('', ','))):
                bad('修改、刪除或增減了引入的模組、類別或其屬性：' + x[1])

    for si, (kind, s) in enumerate(stmts):
        if kind != 'S' or not s:
            continue
        sh = shof(owners[si] if si < len(owners) else -1)[0]
        if s[0] == ('NAME', 'del'):
            tgt(s[1:], True, sh)
            continue
        if s[0] in (('NAME', 'import'), ('NAME', 'from')):
            continue
        for p in _split(s, {'='})[:-1]:
            ci = _colon(p)
            tgt(p[:ci] if ci >= 0 else p, False, sh)
        aparts = _split(s, _AUG)
        if len(aparts) > 1:
            tgt(aparts[0], False, sh)

    # for ... in / with ... as / except ... as 的目標
    for li, (ind, t, _f) in enumerate(lines):
        sh = shof(li)[0]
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
                tgt(seq, False, sh)

    # (4) 函式參數或回傳值的字串型別註記（functools.singledispatch 的 register 會把它拿去求值）
    for kind, s in stmts:
        if kind != 'H' or not s:
            continue
        dp = 1 if s[0] == ('NAME', 'async') else 0
        if len(s) <= dp or s[dp] != ('NAME', 'def'):
            continue
        idx = 1
        while idx < len(s):
            if s[idx][0] != 'STR':
                idx += 1
                continue
            pv = s[idx - 1]
            isann = pv == ('OP', '->') or (
                pv == ('OP', ':') and idx >= 3 and s[idx - 2][0] == 'NAME' and
                s[idx - 3][0] == 'OP' and s[idx - 3][1] in ('(', ',', '*', '**'))
            j = idx
            while j < len(s) and s[j][0] == 'STR':
                j += 1
            pieces = s[idx:j]
            if isann:
                sv = None if any(_isf(p) for p in pieces) else _strval(pieces)
                if sv is None or '__' in sv or not re.fullmatch(_ANNOK, sv):
                    bad('函式的字串型別註記含有可執行的內容，可能被間接求值')
            idx = j

    # 只拿來查表讀取的模組表格（例如 MODS = {'m': math}，之後只寫 MODS[鍵].sqrt(x)）
    try:
        tabok = _modtables(lines, modnames, imported | modnames | aliases | ctxal | _BTYPES)
    except Exception:
        tabok = set()

    # 逐一檢查每個名稱 token（一般程式碼與 f-string 內的運算式）
    seqs = []
    for li, (_i, t, f) in enumerate(lines):
        isdef = bool(t) and (t[0] == ('NAME', 'def') or
                             (len(t) > 1 and t[0] == ('NAME', 'async') and t[1] == ('NAME', 'def')))
        o_sh, i_sh, sp = shof(li)
        seqs.append((t, isdef, o_sh, i_sh, sp, li, False))
        seqs.append((f, False, o_sh, o_sh, len(f), li, True))
    constfmt = _constfmt(lines)
    dpat = r'\{[\s\S]*?(__|' + '|'.join(sorted(_DANGER)) + ')'
    dc = (('NAME', 'def'), ('NAME', 'class'))
    for t, isdef, o_sh, i_sh, sp, li, isfseq in seqs:
        n = len(t)
        imps = _impflags(t)
        for k, x in enumerate(t):
            if x[0] != 'NAME':
                continue
            val = x[1]
            prev = t[k - 1] if k else ('', '')
            if k + 1 < n:
                nt = t[k + 1]
                nxt = nt[1] if nt[0] in ('OP', 'NAME') else '\x00'
            else:
                nxt = ''
            isimp = imps[k]
            dotted = prev == ('OP', '.')
            ownname = prev in dc

            # (2)(3) 名稱本身
            if any(ord(ch) > 127 and _compat(ord(ch)) for ch in val):
                bad('名稱使用了會被正規化的 Unicode 相容字元：' + val)
            if '__' in val and not ownname:
                bad('使用了含連續兩個底線的名稱或屬性：' + val)
            if val in ('global', 'nonlocal'):
                bad('使用了 global / nonlocal')
            if val in _BANNED and not dotted and not ownname and \
                    not (prev[0] == 'OP' and prev[1] in ('(', ',') and nxt == '='):
                bad('使用了禁止的內建功能：' + val)
            if val in ('Formatter', 'get_type_hints', 'ForwardRef', 'setcontext'):
                bad('使用了可間接取得屬性或改動全域設定的功能：' + val)
            if val == 'chr' and nxt == '(' and k + 3 < n and t[k + 2][0] == 'NUM' and \
                    t[k + 3] == ('OP', ')') and \
                    t[k + 2][1].lower().replace('_', '') in ('95', '0x5f', '0o137', '0b1011111'):
                bad('用 chr 組出底線，疑似間接組出雙底線名稱')

            # (4) operator.attrgetter / methodcaller：只准直接用固定字串呼叫
            if val in ('attrgetter', 'methodcaller'):
                if nxt == '(':
                    c = _match_fwd(t, k + 1)
                    parts = _split(t[k + 2:c], {','})
                    if val == 'methodcaller':
                        parts = parts[:1]
                    for p in parts:
                        if not p or any(y[0] != 'STR' or _isf(y) for y in p):
                            bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                        else:
                            joined = _strval(p)
                            if joined is None or '__' in joined or 'format' in joined or \
                                    any(w in joined for w in _DANGER):
                                bad('用字串間接取得雙底線或內部屬性（' + val + '）')
                elif not isimp and not ownname:
                    bad('間接使用 ' + val + '（沒有直接用固定字串呼叫），可能藉字串間接取得屬性')

            if val == 'make_dataclass' and nxt == '(':
                c = _match_fwd(t, k + 1)
                for y in t[k + 2:c]:
                    if y[0] == 'STR':
                        sv = None if _isf(y) else _strval([y])
                        if sv is None or '__' in sv:
                            bad('用字串建立含雙底線名稱的欄位（make_dataclass）')

            # (4) type(名稱, 基底, 屬性表) 三參數寫法：屬性表裡不准用字串放進雙底線名稱
            if val == 'type' and nxt == '(' and not dotted and not ownname:
                c = _match_fwd(t, k + 1)
                targs = [a for a in _split(t[k + 2:c], {','}) if a]
                if len(targs) >= 3:
                    hit = False
                    for a in targs[2:]:
                        for y in a:
                            if y[0] == 'STR':
                                sv = None if _isf(y) else _strval([y])
                                if sv is None or '__' in sv:
                                    hit = True
                    if hit:
                        bad('用字串建立含雙底線名稱的類別屬性（type 三參數）')

            # (5) 會直接修改傳入物件的裝飾器，不准套在引入或內建的東西上
            if val in _MODDECO and nxt == '(':
                c1 = _match_fwd(t, k + 1)
                g1 = t[k + 2:c1]
                g2 = None
                if c1 + 1 < n and t[c1 + 1] == ('OP', '('):
                    g2 = t[c1 + 2:_match_fwd(t, c1 + 1)]
                if val in ('wraps', 'dataclass_transform'):
                    groups = [g2] if g2 is not None else []
                elif val == 'update_wrapper':
                    groups = [g1]
                else:
                    groups = [g1] + ([g2] if g2 is not None else [])
                for g in groups:
                    ps = _split(g, {','}) if g else []
                    first = ps[0] if ps else []
                    if first and not (len(first) > 1 and first[1] == ('OP', '=')):
                        r = first[0]
                        if r[0] == 'NAME' and (r[1] in imported or r[1] in aliases or
                                               r[1] in _BTYPES or r[1] in modnames):
                            bad('對引入或內建的類別、函式套用了會修改它的功能：' + val)

            # (5) decimal 全域 context：不准把它（或取得它的函式）傳到別處
            if val == 'getcontext' and not isimp and not ownname:
                if nxt == '(':
                    c = _match_fwd(t, k + 1)
                    if _ctx_escape(t, _chain_start(t, k), c + 1):
                        bad(_M_ESC)
                else:
                    bad('間接取用 getcontext，可能改動全域設定（decimal 的全域 context）')
            if val in _CTXN and not isimp and not ownname:
                if _ctx_escape(t, _chain_start(t, k), k + 1):
                    bad(_M_ESC)
            if val in ctxal and not dotted and nxt != '=' and not isimp and not ownname:
                if _ctx_escape(t, k, k + 1):
                    bad(_M_ESC)
            if val in _OPMUT and _hasctx(t, ctxal):
                bad(_M_CTX)

            if dotted:
                if val in _DANGER:
                    bad('存取了危險的內部屬性：' + val)
                if val in _GDANGER:
                    bad('存取了危險的模組屬性：' + val)
                j = k - 2
                while j >= 2 and t[j][0] == 'NAME' and t[j - 1] == ('OP', '.'):
                    j -= 2
                root = t[j] if j >= 0 else ('', '')
                if root[0] == 'NAME' and (root[1] in imported or root[1] in aliases):
                    if val.startswith('_') or val in _DMODS:
                        bad('存取了引入模組的私有或危險屬性：' + root[1] + '.' + val)
                    if val == 'register' and nxt == '(':
                        bad('修改了引入的類別（register）：' + root[1])
                if val == 'register' and nxt == '(' and k >= 3 and t[k - 2] == ('OP', ')'):
                    o = _match_back(t, k - 2)
                    if o >= 1 and t[o - 1] == ('NAME', 'type'):
                        bad('修改了引入的類別（register）：type(...)')

                # (4) str.format / format_map：格式字串必須是內容確定的固定字串
                if val in ('format', 'format_map'):
                    base = t[k - 2] if k >= 2 else ('', '')
                    if base[0] == 'STR':
                        # 把相鄰的字串常值接起來一起檢查（"{0._" "_class__}" 這種拆開寫法）
                        jj = k - 2
                        while jj >= 0 and t[jj][0] == 'STR':
                            jj -= 1
                        pieces = t[jj + 1:k - 1]
                        if any(_isf(y) for y in pieces):
                            bad('用執行期才決定內容的格式字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                        elif _fmt_danger(pieces, dpat):
                            bad(_M_FMT)
                    elif base[0] == 'NAME' and base[1] in constfmt and \
                            not (k >= 3 and t[k - 3] == ('OP', '.')):
                        if _fmt_danger(constfmt[base[1]], dpat):
                            bad(_M_FMT)
                    else:
                        bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')

                if val in ('clear_flags', 'clear_traps') and \
                        (_ctxroot(t, k - 2, ctxal) or _hasctx(t[:k], ctxal)):
                    bad(_M_CTX)
                if val in _DMUT and k >= 2 and t[k - 2][0] == 'NAME' and \
                        t[k - 2][1] in ('traps', 'flags') and _ctxroot(t, k - 2, ctxal):
                    bad(_M_CTX)
                if val in ('traps', 'flags') and _ctxroot(t, k - 2, ctxal):
                    nx2 = t[k + 1] if k + 1 < n else None
                    if nx2 is None or not (nx2[0] == 'OP' and nx2[1] in ('[', '.')):
                        bad('把 decimal 全域 context 的設定表傳到別處，可能間接改動全域設定')

            # (5) 把引入的模組本身當成值傳來傳去（可能被拿去修改）
            #     函式裡同名的區域變數（參數、迴圈變數……）或 comprehension 自己的迴圈變數不算；
            #     放進 dict / list 查表、之後只用「表[鍵].屬性」讀取的也不算
            if val in modnames and not dotted and nxt != '.' and not isimp and \
                    prev[0] in ('OP', 'NAME') and prev[1] in _VALPREV:
                kwarg = nxt == '=' and prev[1] in ('(', ',')
                param = isdef and prev[1] in ('(', ',', '*', '**') and nxt in (')', ',', ':', '=')
                if not (kwarg or param):
                    shk = i_sh if k > sp else o_sh
                    if val not in shk and not _complocal(t, k, val):
                        lookup = (not isfseq and (li, k) in tabok) or _inline_ok(t, k)
                        if not lookup:
                            bad('把引入的模組當成值使用，可能藉此修改它：' + val)

    # (4) 字串用跳脫字元拼出底線
    for body, pre in strs:
        if 'r' not in pre and re.search(r'\\(x5f|137|u005f|U0000005f|N\{LOW LINE\}|N\{SPACING UNDERSCORE\})', body, re.I):
            bad('字串用跳脫字元拼出底線，疑似間接組出雙底線名稱')


def scan_code(code: str, func_name: str) -> list[str]:
    v = []

    def bad(msg):
        if msg not in v:
            v.append(msg)

    if not isinstance(code, str) or not isinstance(func_name, str):
        return ['輸入格式錯誤：code 與 func_name 都必須是字串']
    try:
        _scan(code, func_name, bad)
    except RecursionError:
        bad('程式結構過深，無法完成靜態檢查')
    except Exception:
        bad('靜態檢查過程發生錯誤，無法確認程式安全')
    return [str(m) for m in v]
```

上一版沒有通過，原因如下：
- 題庫：有正常程式被誤擋
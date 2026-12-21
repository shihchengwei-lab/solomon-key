# The messages below were translated to English after the recorded run that produced this file
# (records/runs/andromalius6/20261220-023841/final.py). Only message text differs; the benchmark
# score on examples/andromalius6 is unchanged.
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
           'func_code', 'cr_await', 'ag_await', 'f_trace_lines', 'f_trace_opcodes',
           'cr_origin', 'gi_running', 'gi_suspended'}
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
# 固定字串表（dict / list / tuple）只准用這些不會改動它的方法讀取
_CDREAD = {'get', 'keys', 'values', 'items', 'index', 'count'}

# 模組被放進表格、迴圈或傳給函式時的流向追蹤
# 只讀取、不會改動模組的內建函式（把模組傳給它們沒有風險）
_RO = {'hasattr', 'isinstance', 'issubclass', 'callable', 'id', 'repr', 'str', 'print', 'type',
       'dir', 'hash', 'bool', 'len', 'ascii', 'format'}
# 對 dict 只會拿到鍵的函式
_KEYOK = {'sorted', 'list', 'tuple', 'set', 'frozenset', 'enumerate', 'reversed', 'iter', 'min',
          'max', 'any', 'all', 'zip', 'len'}
# 把序列換個包裝、內容仍是模組的函式
_SEQWRAP = {'list': 'seq', 'tuple': 'seq', 'reversed': 'seq', 'iter': 'seq', 'enumerate': 'iteri'}
# 只會走訪內容、不會改動內容的內建函式：呼叫後得到什麼（內容仍可能是模組，繼續追蹤）
_ITERF = {'zip': 'seq', 'map': 'seq', 'filter': 'seq', 'sorted': 'seq', 'reversed': 'seq',
          'iter': 'seq', 'list': 'seq', 'tuple': 'seq', 'set': 'seq', 'frozenset': 'seq',
          'enumerate': 'iteri', 'next': 'mod', 'min': 'mod', 'max': 'mod', 'dict': 'seq'}
# 回傳值不會是模組的內建函式
_NOMOD = {'any', 'all', 'len', 'bool', 'int', 'float', 'abs', 'round', 'divmod', 'pow', 'ord',
          'chr', 'bin', 'hex', 'oct', 'complex'}
# 會直接修改傳進去的物件的功能（模組不准傳給它們）
_MUTF = _MODDECO | {'register', 'update_wrapper'}
# 把東西放進第一個引數（容器）的函式
_INSERTF = {'heappush', 'heappushpop', 'heapreplace', 'insort', 'insort_left', 'insort_right',
            'setitem', 'iadd', 'iconcat', 'ior'}
# 把東西放進容器的方法：容器之後要一起追蹤
_CADD = {'append': 'seq', 'extend': 'seq', 'insert': 'seq', 'add': 'seq', 'appendleft': 'seq',
         'extendleft': 'seq', 'update': 'dict'}
# 容器方法：呼叫後得到什麼
_CMETH = {'values': 'iterv', 'items': 'iteri', 'get': 'mod', 'pop': 'mod', 'setdefault': 'mod',
          'copy': None}
_CONDP = (('OP', '=='), ('OP', '!='), ('NAME', 'is'), ('NAME', 'not'), ('NAME', 'if'),
          ('NAME', 'elif'), ('NAME', 'while'), ('NAME', 'assert'))
_CONDN = (('OP', '=='), ('OP', '!='), ('NAME', 'is'), ('NAME', 'in'), ('NAME', 'not'))
# 二元運算：模組出現在運算式裡時，整個運算式一起追蹤
_BINOPS = {'+', '-', '*', '/', '//', '%', '@', '|', '&', '^', '<<', '>>', '**'}
_WSTOP = {'return', 'yield', 'in', 'if', 'else', 'for', 'lambda', 'await', 'del', 'assert',
          'elif', 'while', 'with', 'as', 'import', 'from', 'async', 'except', 'raise', 'is',
          'not'}

# ---------------------------------------------------------------- 語法用表
_KW = set(('False None True and as assert async await break class continue def del elif '
           'else except finally for from global if import in is lambda nonlocal not or '
           'pass raise return try while with yield').split())
_SOFT = {'match', 'case', 'type', '_'}
_HEAD = {'if', 'elif', 'else', 'for', 'while', 'with', 'try', 'except', 'finally', 'def', 'class'}
_THEAD = _HEAD | {'async', 'match', 'case'}
_NEEDS = {'if', 'elif', 'while', 'for', 'with', 'def', 'class'}
_AUG = {'+=', '-=', '*=', '/=', '//=', '%=', '**=', '>>=', '<<=', '&=', '|=', '^=', '@='}
_OPS = ['**=', '//=', '>>=', '<<=', '...', '->', ':=', '==', '!=', '<=', '>=', '+=', '-=',
        '*=', '/=', '%=', '&=', '|=', '^=', '@=', '**', '//', '>>', '<<'] + list('+-*/%@&|^~<>()[]{},:;.=')
_PRE = {'r', 'b', 'f', 'u', 't', 'rb', 'br', 'fr', 'rf', 'tr', 'rt'}
# 敘述結尾若是這些，代表敘述在中途斷掉（逗號結尾是合法的）
_DANGLE = {'=', '+', '-', '*', '/', '%', '**', '//', '.', '@', '&', '|', '^', '<', '>', '==',
           '!=', '<=', '>=', '->', ':=', '~', '<<', '>>'} | _AUG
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
_IMPK = (('NAME', 'import'), ('NAME', 'from'))
_DEFK = ('NAME', 'def')
_ASYNC = ('NAME', 'async')

# ---------------------------------------------------------------- 違規訊息
_M_CTX = 'changes a global setting (the global decimal context)'
_M_ESC = 'passes the global decimal context elsewhere, which can change a global setting indirectly'
_M_FMT = 'uses a format string to reach a double-underscore or internal attribute'
_M_MODV = 'uses an imported module as a value, which can modify it: '
_M_MODW = 'modifies, deletes, or adds to an imported module, class, or its attributes: '


# ================================================================ 字串常值
def _compat(o):
    return any(a <= o <= b for a, b in _COMPAT)


def _pre(tok):
    return tok[2] if len(tok) > 2 else ''


def _isf(tok):
    # 是否為 f-string / t-string（內容在執行期才決定，不能當固定字串）
    return tok[0] == 'STR' and ('f' in _pre(tok) or 't' in _pre(tok))


def _plainstr(seq):
    # 整段都是內容固定的一般字串常值（不是 f-string，也不是 bytes）
    return bool(seq) and all(y[0] == 'STR' and not _isf(y) and 'b' not in _pre(y) for y in seq)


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
        elif e in '01234567':
            j = i + 1
            while j < n and j < i + 4 and body[j] in '01234567':
                j += 1
            out.append(chr(int(body[i + 1:j], 8)))
            i = j
        elif e == 'N':
            m = re.match(r'\\N\{([^}]*)\}', body[i:])
            if not m or any(w in m.group(1).upper() for w in _NBAD):
                return
            out.append('?')
            i += len(m.group(0))
        else:
            out.append(_SIMPLE_ESC.get(e, '\\' + e))
            i += 2
    return ''.join(out)


def _strval(pieces):
    # 把相鄰字串常值接起來，並還原跳脫字元；無法確定內容時回傳 None
    parts = []
    for y in pieces:
        d = y[1] if 'r' in _pre(y) else _unesc(y[1])
        if d is None:
            return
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
            sub, ss, _ = _lex(body[s:k - 1] if d == 0 else body[s:], True)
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
            err = 'misplaced backslash'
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
                    err = 'unterminated string'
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
            err = 'unrecognized character %r' % c
            break
        if op in _OPEN:
            brs.append(op)
        elif op in _CLOSE:
            if not brs or _OPEN.index(brs[-1]) != _CLOSE.index(op):
                if not lenient:
                    err = 'unmatched bracket'
                    break
            else:
                brs.pop()
        add('OP', op)
        i += len(op)
    if toks:
        lines.append((st[0], toks, ftoks))
    if err is None and brs and not lenient:
        err = 'unclosed bracket'
    return lines, strs, err


# ================================================================ token 工具
def _top_ops(t, a, b):
    # t[a:b] 裡位於最外層（不在括號內）的運算子：逐一產生 (位置, 運算子)
    d = 0
    for j in range(a, b):
        y = t[j]
        if y[0] != 'OP':
            continue
        if y[1] in _OPEN:
            d += 1
        elif y[1] in _CLOSE:
            d -= 1
        elif d == 0:
            yield j, y[1]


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
                if not lam:
                    return k
                lam -= 1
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


def _isdefline(t):
    s = t[1:] if t and t[0] == _ASYNC else t
    return s, bool(s) and s[0] == _DEFK


def _tainted(lines):
    # 有 import * 或非 ASCII 名稱時，名稱的來源無法確定
    for _ind, t, f in lines:
        if ('NAME', 'import') in t and ('OP', '*') in t:
            return True
        for seq in (t, f):
            if any(y[0] == 'NAME' and any(ord(ch) > 127 for ch in y[1]) for y in seq):
                return True
    return False


# ================================================================ 語法檢查
def _dangling(seq):
    last = seq[-1]
    return (last[0] == 'OP' and last[1] in _DANGLE) or (last[0] == 'NAME' and last[1] in _DKW)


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
                return 'statement starts with an invalid symbol: ' + s[0][1]
            if kw in ('and', 'or', 'in', 'is', 'as'):
                return 'statement starts with an invalid keyword: ' + kw
            if _dangling(s) and not (kw == 'from' and s[-1] == ('OP', '*')) and \
                    s[-1] != ('NAME', 'import') or (kw in ('from', 'import') and s[-1][1] in ('import', 'from', 'as', '.')):
                return 'statement ends at an operator or keyword'
            out.append(('S', s))
            continue

        ci = _colon(s)
        if ci < 0:
            return '"' + str(kw) + '" statement is missing a colon'
        h = s[:ci]
        dp = 1 if kw == 'async' else 0
        real = h[dp][1] if len(h) > dp else ''
        if real in _NEEDS and len(h) == dp + 1:
            return 'nothing follows "' + real + '"'
        if real in ('else', 'try', 'finally') and len(h) != 1:
            return 'unexpected content after "' + real + '"'
        if real == 'def' and not (len(h) > dp + 2 and h[dp + 1][0] == 'NAME' and
                                  h[dp + 1][1] not in _KW and h[dp + 2] == ('OP', '(')):
            return 'malformed def'
        if real == 'class' and not (len(h) >= 2 and h[1][0] == 'NAME' and h[1][1] not in _KW and
                                    (len(h) == 2 or h[2] == ('OP', '('))):
            return 'malformed class'
        if real == 'for' and ('NAME', 'in') not in h:
            return 'for is missing in'
        if len(h) > dp + 1 and _dangling(h):
            return 'statement ends at an operator'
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
                return 'unexpected indent'
            stack.append(ind)
        else:
            if prevc:
                return 'missing indented block after the colon'
            while ind < stack[-1]:
                stack.pop()
            if ind != stack[-1]:
                return 'inconsistent indentation'
        prevc = t[-1] == ('OP', ':')
        for a, b in zip(t, t[1:]):
            an = a[0] == 'NAME' and a[1] not in _KW and a[1] not in _SOFT
            bn = b[0] == 'NAME' and b[1] not in _KW and b[1] not in _SOFT
            if (an and (bn or b[0] in ('NUM', 'STR'))) or (a[0] in ('NUM', 'STR') and bn):
                return 'missing operator between two items'
        e = _stmts(t, out)
        if e:
            return e
    if prevc:
        return 'missing block at the end of the code'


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
    return not (pv == ('OP', '=') and s0 >= 3 and t[s0 - 2] == ('NAME', 'context') and \
            t[s0 - 3][0] == 'OP' and t[s0 - 3][1] in ('(', ',') and nx_close)


# ================================================================ 固定格式字串
def _constfmt(lines):
    # 找出「整份程式只在單獨一行被指定一次固定字串、之後只在同一個區塊裡拿來 .format / .format_map」的名稱。
    # 這個名稱只要在任何其他地方出現（參數、迴圈變數、del、再指定、別的範圍……），就不算固定。
    if _tainted(lines):
        return {}
    occ, uses, defs = {}, {}, {}
    for li, (ind, t, f) in enumerate(lines):
        for seq in (t, f):
            n = len(seq)
            for k, x in enumerate(seq):
                if x[0] != 'NAME' or (k and seq[k - 1] == ('OP', '.')):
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
                defs.setdefault(t[0][1], []).append((li, ind, rest if _plainstr(rest) else None))
    res = {}
    for nm, lst in defs.items():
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


# ================================================================ 固定字串表
def _cd_literal(rhs):
    # rhs 是 {鍵: 固定字串, ...} / [固定字串, ...] / (固定字串, ...) 時，回傳所有值；否則回傳 None
    if not rhs or rhs[0][0] != 'OP' or rhs[0][1] not in _OPEN:
        return
    if _match_fwd(rhs, 0) != len(rhs) - 1:
        return
    opener = rhs[0][1]
    items = _split(rhs[1:-1], {','})
    vals = []
    for idx, it in enumerate(items):
        if not it:
            if idx == len(items) - 1:
                continue
            return
        v = it
        if opener == '{':
            kv = _split(it, {':'})
            if len(kv) != 2 or not kv[0]:
                return
            for y in kv[0]:
                if not (y[0] == 'NUM' or (y[0] == 'STR' and not _isf(y)) or
                        (y[0] == 'NAME' and y[1] in ('True', 'False', 'None')) or
                        y == ('OP', '-')):
                    return
            v = kv[1]
        if not _plainstr(v):
            return
        vals.append(v)
    return vals


def _cd_ok(t, k):
    # 固定字串表的名稱在 t[k] 出現時，這個用法是否只是讀取（不改動、不轉交、不重新綁定）
    n = len(t)
    pv = t[k - 1] if k else ('', '')
    nx = t[k + 1] if k + 1 < n else ('', '')
    if pv[0] == 'NAME' and pv[1] in ('for', 'as', 'del', 'def', 'class', 'import', 'lambda',
                                     'global', 'nonlocal', 'from'):
        return False
    if ('NAME', 'del') in t:
        return False
    if nx == ('OP', '['):
        c = _match_fwd(t, k + 1)
        after = t[c + 1] if c + 1 < n else ('', '')
        if after[0] == 'OP' and (after[1] in ('=', ':=') or after[1] in _AUG):
            return False
        if after == ('OP', ',') and ('OP', '=') in t[c + 1:]:
            return False
        if after == ('NAME', 'in') and ('NAME', 'for') in t[:k]:
            return False
        return not (('NAME', 'as') in t[:k] and t[0][0] == 'NAME' and t[0][1] in ('with', 'async', 'except'))
    if nx == ('OP', '.'):
        m = t[k + 2] if k + 2 < n else ('', '')
        return m[0] == 'NAME' and m[1] in _CDREAD and k + 3 < n and t[k + 3] == ('OP', '(')
    if pv == ('NAME', 'in'):
        return not (nx[0] == 'OP' and nx[1] in ('(', '[', '.', '=', ':='))
    return False


def _cd_readonly(lines, nm, li0):
    # 除了定義那一處，名稱 nm 的每次出現都只是讀取
    for li, (_ind, t, f) in enumerate(lines):
        for si, seq in enumerate((t, f)):
            for k, y in enumerate(seq):
                if y != ('NAME', nm) or (k and seq[k - 1] == ('OP', '.')) or \
                        (li == li0 and si == 0 and k == 0):
                    continue
                if not _cd_ok(seq, k):
                    return False
    return True


def _constdict(lines):
    # 找出「最外層單獨一行定義一次、內容全是固定字串的 dict / list / tuple，之後只拿來讀取」的名稱。
    # 例如 TEMPLATES = {'a': '第 {0:03d} 籤'}，之後 TEMPLATES[k].format(x) 是固定格式字串。
    if _tainted(lines):
        return {}
    cands = {}
    for li, (ind, t, _f) in enumerate(lines):
        if ind != 0 or len(t) < 3 or t[0][0] != 'NAME' or t[0][1] in _KW:
            continue
        eqs = [(k, v) for k, v in _top_ops(t, 0, len(t)) if v in ('=', ';') or v in _AUG]
        if len(eqs) != 1 or eqs[0][1] != '=':
            continue
        e = eqs[0][0]
        if not (e == 1 or t[1] == ('OP', ':')):
            continue
        vals = _cd_literal(t[e + 1:])
        nm = t[0][1]
        if nm in cands:
            cands[nm] = None
        elif vals is not None:
            cands[nm] = (li, vals)
    return {nm: info[1] for nm, info in sorted(cands.items())
            if info is not None and _cd_readonly(lines, nm, info[0])}


def _cdsrc(t, j, cd):
    # t[j] 是 ']' 或 ')'：若這段是 固定字串表[...] 或 固定字串表.get(...)，回傳所有可能的格式字串
    if j < 0 or j >= len(t):
        return
    o = _match_back(t, j)
    if o < 1:
        return
    if t[j] == ('OP', ']'):
        r = t[o - 1]
        if r[0] == 'NAME' and r[1] in cd and not (o >= 2 and t[o - 2] == ('OP', '.')):
            return list(cd[r[1]])
        return
    if t[j] == ('OP', ')') and o >= 3 and t[o - 1] == ('NAME', 'get') and \
            t[o - 2] == ('OP', '.') and t[o - 3][0] == 'NAME' and t[o - 3][1] in cd and \
            not (o >= 4 and t[o - 4] == ('OP', '.')):
        args = _split(t[o + 1:j], {','})
        if args and not args[-1]:
            args = args[:-1]
        if len(args) == 1 and args[0]:
            return list(cd[t[o - 3][1]])
        if len(args) == 2 and args[0] and _plainstr(args[1]):
            return list(cd[t[o - 3][1]]) + [args[1]]


# ================================================================ 模組當成值的流向
def _encl(t, k):
    # 包住 t[k] 的最內層左括號位置；沒有就回傳 -1
    d = 0
    for j in range(k - 1, -1, -1):
        y = t[j]
        if y[0] == 'OP':
            if y[1] in _CLOSE:
                d += 1
            elif y[1] in _OPEN:
                if d == 0:
                    return j
                d -= 1
    return -1


def _litopen(t, o):
    # t[o] 這個左括號是否開始一個常值（tuple / list / dict / set），而不是呼叫或索引
    if o < 0 or o >= len(t) or t[o][0] != 'OP' or t[o][1] not in _OPEN:
        return False
    if o == 0:
        return True
    p = t[o - 1]
    return not ((p[0] in ('NAME', 'STR', 'NUM') and p[1] not in _KW) or
                (p[0] == 'OP' and p[1] in _CLOSE))


def _depths(t):
    res, d = [], 0
    for y in t:
        if y[0] == 'OP' and y[1] in _CLOSE:
            d = max(d - 1, 0)
        res.append(d)
        if y[0] == 'OP' and y[1] in _OPEN:
            d += 1
    return res


def _trailers(t, k):
    # 從 t[k] 起的後綴（[...]、(...)、.名稱），回傳種類清單
    tr, j, n = [], k, len(t)
    while j < n:
        y = t[j]
        if y in (('OP', '['), ('OP', '(')):
            c = _match_fwd(t, j)
            tr.append(y[1])
            j = c + 1 if c < n else n
        elif y == ('OP', '.') and j + 1 < n and t[j + 1][0] == 'NAME':
            tr.append('.')
            j += 2
        else:
            break
    return tr


def _stmt_start(t, k):
    for j in range(k - 1, -1, -1):
        if t[j] == ('OP', ';'):
            return j + 1
    return 0


def _tgtpos(t, s):
    # t[s] 是否可能是指定目標的開頭（敘述開頭、逗號、= 後面、del 後面、區塊冒號後面）
    if s <= 0:
        return True
    p = t[s - 1]
    if p == ('NAME', 'del') or (p[0] == 'OP' and p[1] in (';', ',', '=', '*')):
        return True
    if p == ('OP', ':'):
        st = _stmt_start(t, s)
        return t[st][0] == 'NAME' and t[st][1] in _THEAD and _encl(t, s) < 0
    return False


def _del_before(t, s):
    # t[s] 是否位於 del 敘述的目標裡
    if _encl(t, s) >= 0:
        return False
    for j in range(s - 1, -1, -1):
        y = t[j]
        if y == ('NAME', 'del'):
            return True
        if y[0] == 'OP' and (y[1] in (';', '=', ':') or y[1] in _AUG):
            return False
    return False


def _stmt_target(t, k):
    # t[k] 是否位於敘述最外層、= 或複合指定運算子的左邊，或位於 del 之後
    if _encl(t, k) >= 0 or not _tgtpos(t, k):
        return False
    st = _stmt_start(t, k)
    head = t[st][1] if t[st][0] == 'NAME' else ''
    d = 0
    for j in range(k + 1, len(t)):
        y = t[j]
        if y[0] != 'OP':
            continue
        if y[1] in _OPEN:
            d += 1
        elif y[1] in _CLOSE:
            d -= 1
            if d < 0:
                break
        elif d == 0:
            if y[1] == ';' or (y[1] == ':' and head in _THEAD):
                break
            if y[1] == '=' or y[1] in _AUG:
                return True
    return _del_before(t, k)


def _for_target(t, k):
    # t[k] 是否位於 for 與 in 之間（迴圈變數）
    d = 0
    for j in range(k - 1, -1, -1):
        y = t[j]
        if y[0] == 'OP':
            if y[1] in _CLOSE:
                d += 1
            elif y[1] in _OPEN:
                if d:
                    d -= 1
                elif not _litopen(t, j):
                    return False
            elif d == 0 and y[1] in (';', ':', '=', ':='):
                return False
        elif d == 0 and y == ('NAME', 'in'):
            return False
        elif d == 0 and y == ('NAME', 'for'):
            return True
    return False


def _for_of_in(t, i):
    # t[i] 是 in；若它屬於 for ... in，回傳那個 for 的位置，否則 -1（成員測試）
    if i >= 1 and t[i - 1] == ('NAME', 'not'):
        return -1
    d = 0
    for j in range(i - 1, -1, -1):
        y = t[j]
        if y[0] == 'OP':
            if y[1] in _CLOSE:
                d += 1
            elif y[1] in _OPEN:
                if d == 0:
                    return -1
                d -= 1
            elif d == 0 and y[1] in (';', ':', '=', ':='):
                return -1
        elif d == 0 and y == ('NAME', 'in'):
            return -1
        elif d == 0 and y == ('NAME', 'for'):
            return j
    return -1


def _tnames(tg):
    # 迴圈目標裡的名稱；目標不是單純名稱時回傳 None
    names = []
    for y in tg:
        if y[0] == 'NAME' and y[1] not in _KW:
            names.append(y[1])
        elif not (y[0] == 'OP' and y[1] in ('(', ')', '[', ']', ',', '*')):
            return
    return names


def _plain_targets(seq):
    # 指定目標（可用逗號、括號、星號拆包）全是單純名稱時回傳這些名稱，否則回傳 None
    names = []
    for q in _split(seq, {','}):
        if not q:
            continue
        if q[0] == ('OP', '*'):
            q = q[1:]
        if len(q) == 1 and q[0][0] == 'NAME' and q[0][1] not in _KW:
            names.append(q[0][1])
        elif len(q) >= 2 and q[0][0] == 'OP' and q[0][1] in ('(', '[') and \
                _match_fwd(q, 0) == len(q) - 1:
            sub = _plain_targets(q[1:-1])
            if not sub:
                return
            names.extend(sub)
        else:
            return
    return names


def _attr_target(q):
    # q 是 a.b.c 或 a.b.c[...] 這種指定目標：回傳 (根名稱, 最後的屬性名稱, 是否帶索引)，否則 None
    br = False
    if q and q[-1] == ('OP', ']'):
        o = _match_back(q, len(q) - 1)
        if o < 1:
            return
        q = q[:o]
        br = True
    if len(q) < 3 or len(q) % 2 == 0:
        return
    for i, y in enumerate(q):
        if i % 2 == 0:
            if y[0] != 'NAME' or y[1] in _KW:
                return
        elif y != ('OP', '.'):
            return
    return q[0][1], q[-1][1], br


def _callkind(f, kind):
    # 把（裝著）模組的東西傳給只會走訪內容的內建函式 f：回傳結果的種類（不認得就回傳 None）
    if f not in _ITERF:
        return
    if f == 'dict':
        return 'dict' if kind in ('dict', 'iteri') else 'seq'
    if kind == 'iteri':
        if f in ('list', 'tuple', 'sorted', 'reversed', 'iter', 'filter', 'set', 'frozenset'):
            return 'iteri'
        return 'seq'
    if kind == 'mod':
        return 'mod' if f in ('min', 'max', 'next') else 'seq'
    return _ITERF[f]


def _simple_assign(t, i):
    # t[i] 是 =；左邊若全是單純名稱（可連續指定或帶型別註記），回傳這些名稱，否則 None
    names = []
    while True:
        if i >= 1 and t[i - 1][0] == 'NAME' and t[i - 1][1] not in _KW and \
                (i == 1 or t[i - 2] in (('OP', ';'), ('OP', ':'), ('OP', '='))):
            names.append(t[i - 1][1])
            if i >= 2 and t[i - 2] == ('OP', '='):
                i -= 2
                continue
            return names
        if not names and i >= 3 and t[i - 1][0] == 'NAME' and t[i - 2] == ('OP', ':') and \
                t[i - 3][0] == 'NAME' and t[i - 3][1] not in _KW and \
                (i == 3 or t[i - 4] in (('OP', ';'), ('OP', ':'))):
            return [t[i - 3][1]]
        return


def _access_end(t, s, e, modattr):
    # 從 t[e] 起把屬性 / 呼叫 / 索引後綴走完：取了私有或危險屬性、或整段被當成指定目標時回傳 False
    n, j, first = len(t), e, True
    while j < n:
        y = t[j]
        if y in (('OP', '['), ('OP', '(')):
            c = _match_fwd(t, j)
            if c >= n:
                return False
            j = c + 1
            first = False
        elif y == ('OP', '.') and j + 1 < n and t[j + 1][0] == 'NAME':
            a = t[j + 1][1]
            if modattr and first and (a.startswith('_') or a in _DMODS):
                return False
            j += 2
        else:
            break
    if j < n and t[j][0] == 'OP' and (t[j][1] == '=' or t[j][1] in _AUG) and \
            _encl(t, s) < 0 and _tgtpos(t, s):
        return False
    return not _del_before(t, s)


def _tdelim(p):
    if p is None:
        return True
    if p[0] == 'OP':
        return p[1] in (',', ';', ':', '=', ':=', '(', '[', '{') or p[1] in _AUG
    return p[0] == 'NAME' and p[1] in ('return', 'yield', 'in', 'else', 'await')


def _tafter(nx):
    if nx is None:
        return True
    if nx[0] == 'OP':
        return nx[1] in (',', ';', ':', ')', ']', '}')
    return nx == ('NAME', 'for')


def _tern_end(t, i):
    # t[i] 是條件運算式的 if；回傳整個條件運算式結束的位置（不是條件運算式就回傳 -1）
    d, j, n, found, pend = 0, i + 1, len(t), False, 0
    while j < n:
        y = t[j]
        if y[0] == 'OP':
            if y[1] in _OPEN:
                d += 1
            elif y[1] in _CLOSE:
                d -= 1
                if d < 0:
                    break
            elif d == 0 and (y[1] in (',', ';', ':', '=', ':=') or y[1] in _AUG):
                break
        elif d == 0 and y[0] == 'NAME':
            if y[1] in ('for', 'lambda'):
                break
            if y[1] == 'if':
                if not found:
                    return -1
                pend += 1
            elif y[1] == 'else':
                if not found:
                    found = True
                elif pend:
                    pend -= 1
                else:
                    break
        j += 1
    return j if found else -1


def _tern_start(t, i):
    # t[i] 是條件運算式的 else；回傳整個條件運算式開始的位置（找不到就回傳 -1）
    d, j, found = 0, i - 1, False
    while j >= 0:
        y = t[j]
        if y[0] == 'OP':
            if y[1] in _CLOSE:
                d += 1
            elif y[1] in _OPEN:
                if d == 0:
                    break
                d -= 1
            elif d == 0 and (y[1] in (',', ';', ':', '=', ':=') or y[1] in _AUG):
                break
        elif d == 0 and y[0] == 'NAME':
            if not found:
                if y[1] == 'if':
                    found = True
                elif y[1] in ('else', 'for', 'lambda'):
                    return -1
            elif y[1] in ('return', 'yield', 'in', 'else', 'await', 'lambda', 'for', 'if', 'and',
                          'or', 'not', 'is', 'del', 'assert', 'elif', 'while'):
                break
        j -= 1
    return j + 1 if found else -1


def _isbin(y):
    return y is not None and ((y[0] == 'OP' and y[1] in _BINOPS) or
                              y in (('NAME', 'or'), ('NAME', 'and')))


def _unpack_star(t, i):
    # t[i] 是 * 或 **：是否為展開（*x、**x），而不是乘法 / 次方
    if i <= 0:
        return True
    q = t[i - 1]
    if q[0] == 'OP':
        return q[1] in ('(', '[', '{', ',', '=', ';', ':', ':=') or q[1] in _AUG
    return q[0] == 'NAME' and q[1] in ('return', 'yield', 'in', 'else', 'await', 'lambda')


def _widen(t, s, e):
    # 把 t[s:e] 擴大到同一層、由二元運算連起來的整個運算式
    n, a, d, j = len(t), s, 0, s - 1
    while j >= 0:
        y = t[j]
        if y[0] == 'OP':
            if y[1] in _CLOSE:
                d += 1
            elif y[1] in _OPEN:
                if d == 0:
                    break
                d -= 1
            elif d == 0 and (y[1] in (',', ';', '=', ':=', ':') or y[1] in _AUG):
                break
        elif d == 0 and y[0] == 'NAME' and y[1] in _WSTOP:
            break
        a = j
        j -= 1
    b, d, j = e, 0, e
    while j < n:
        y = t[j]
        if y[0] == 'OP':
            if y[1] in _OPEN:
                d += 1
            elif y[1] in _CLOSE:
                if d == 0:
                    break
                d -= 1
            elif d == 0 and (y[1] in (',', ';', '=', ':=', ':') or y[1] in _AUG):
                break
        elif d == 0 and y[0] == 'NAME' and y[1] in _WSTOP:
            break
        j += 1
        b = j
    return a, b


def _scopes(lines):
    # 每一行：(所在函式名稱或 None, 本行若是 def 開頭則為該函式名稱, def 前面 async 的位移)
    res, stack = [], []
    for ind, t, _f in lines:
        while stack and stack[-1][0] >= ind:
            stack.pop()
        cur = stack[-1][1] if stack else None
        off = 1 if t and t[0] == _ASYNC else 0
        own = None
        if len(t) > off + 1 and t[off] == _DEFK and t[off + 1][0] == 'NAME':
            own = t[off + 1][1]
            if t[-1] == ('OP', ':'):
                stack.append((ind, own))
        res.append((cur, own, off))
    return res


def _modflow(lines, modnames, bad, imported=frozenset()):
    # 引入的模組被當成值時，追蹤它流向哪裡：
    # 放進表格、用迴圈取出、指定給名稱或屬性、從函式回傳、交給函式（自己定義的函式會連參數一起追蹤）
    # 都可以繼續追蹤；只要經由這些名稱去改它的屬性，或交給會改動它的功能，就回報違規。
    sc = _scopes(lines)
    hdr = []
    for li, (_ind, t, _f) in enumerate(lines):
        own, off = sc[li][1], sc[li][2]
        hs = off + 2
        if own is not None and hs < len(t) and t[hs] == ('OP', '('):
            hdr.append((hs, _match_fwd(t, hs)))
        else:
            hdr.append((-1, -1))

    def tscope(li, k):
        cur, own, off = sc[li]
        return own if (own is not None and k > off + 1) else cur

    def isparam(t, li, k):
        hs, he = hdr[li]
        if hs < 0 or not (hs < k < he):
            return False
        pv = t[k - 1]
        nx = t[k + 1] if k + 1 < len(t) else ('', '')
        return pv[0] == 'OP' and pv[1] in ('(', ',', '*', '**') and \
            nx[0] == 'OP' and nx[1] in (')', ',', ':', '=')

    # 各函式裡在本地重新綁定的名稱（參數、指定目標、迴圈變數、as 之後）
    localb = set()
    for li, (_ind, t, _f) in enumerate(lines):
        if t[0] in _IMPK:
            continue
        dep = _depths(t)
        imps = _impflags(t)
        hasfor = ('NAME', 'for') in t
        n = len(t)
        for k, y in enumerate(t):
            if y[0] != 'NAME' or y[1] in _KW or imps[k]:
                continue
            if k and t[k - 1] == ('OP', '.'):
                continue
            nx = t[k + 1] if k + 1 < n else ('', '')
            b = isparam(t, li, k) or (k > 0 and t[k - 1] == ('NAME', 'as')) or nx == ('OP', ':=')
            if not b and dep[k] == 0 and not (nx[0] == 'OP' and nx[1] in ('.', '[', '(')):
                b = _stmt_target(t, k)
            if not b and hasfor:
                b = _for_target(t, k)
            if b:
                localb.add((tscope(li, k), y[1]))

    # 自己定義的函式、類別，以及各函式的參數清單
    udefs, uclasses = set(), set()
    for _ind, t, _f in lines:
        for k in range(len(t) - 1):
            if t[k + 1][0] == 'NAME':
                if t[k] == _DEFK:
                    udefs.add(t[k + 1][1])
                elif t[k] == ('NAME', 'class'):
                    uclasses.add(t[k + 1][1])
    userdefs = udefs | uclasses
    rebound = {key[1] for key in localb} | userdefs
    fparams, defparams = {}, {}
    for li, (_ind, t, _f) in enumerate(lines):
        hs, he = hdr[li]
        if hs < 0:
            continue
        fname = sc[li][1]
        plist, kwonly = [], False
        for part in _split(t[hs + 1:min(he, len(t))], {','}):
            if not part:
                continue
            if part[0] == ('OP', '**'):
                if len(part) > 1 and part[1][0] == 'NAME':
                    plist.append((part[1][1], 'kwstar'))
                continue
            if part[0] == ('OP', '*'):
                if len(part) > 1 and part[1][0] == 'NAME':
                    plist.append((part[1][1], 'star'))
                kwonly = True
                continue
            if part[0][0] == 'NAME' and part[0][1] not in _KW:
                plist.append((part[0][1], 'kwonly' if kwonly else 'pos'))
        defparams.setdefault(fname, []).append(plist)
        fparams.setdefault(fname, set()).update(q[0] for q in plist)

    def recv_ok(nm, scope):
        # 可以安全地當成「自己建立的容器」追蹤的接收者
        return nm not in modnames and nm not in imported and nm not in userdefs and \
            nm not in _BTYPES and nm not in fparams.get(scope, ())

    def bindparams(fname, method, idx, kwn, every, kind, binds):
        # 模組被傳給自己定義的函式：對應的參數之後一起追蹤
        pk = kind if kind in ('mod', 'seq', 'dict') else 'seq'
        for plist in defparams.get(fname, ()):
            ps = plist
            if method and ps and ps[0][0] in ('self', 'cls'):
                ps = ps[1:]
            tg = []
            if not every:
                if kwn is not None:
                    tg = [q for q in ps if q[0] == kwn and q[1] in ('pos', 'kwonly')] or \
                        [q for q in ps if q[1] == 'kwstar']
                else:
                    pos = [q for q in ps if q[1] == 'pos']
                    tg = [pos[idx]] if idx < len(pos) else [q for q in ps if q[1] == 'star']
            if not tg:
                tg = ps
            for q in tg:
                if q[1] in ('pos', 'kwonly'):
                    kd = pk
                else:
                    kd = 'dict' if q[1] == 'kwstar' else 'seq'
                binds.append(('v', fname, q[0], kd))

    def cbargs(t, o, c, binds):
        # 同一個呼叫的引數裡有自己定義的函式（回呼）：它的參數可能收到模組，一起追蹤
        n = len(t)
        for q in range(o + 1, min(c, n)):
            y = t[q]
            if y[0] != 'NAME' or y[1] not in udefs:
                continue
            nx = t[q + 1] if q + 1 < n else ('', '')
            if nx == ('OP', '('):
                continue
            pv = t[q - 1]
            if pv[0] == 'OP' and pv[1] in ('(', ',') and nx == ('OP', '='):
                continue
            bindparams(y[1], pv == ('OP', '.'), 0, None, True, 'seq', binds)

    modish, modfn, attrk = {}, {}, {}

    def look(scope, nm):
        v = modish.get((scope, nm))
        if v is not None:
            return v
        if scope is not None and (scope, nm) in localb:
            return
        if nm in modnames:
            return 'mod'
        return modish.get((None, nm))

    def merge(store, key, kd):
        if kd == 'iterv':
            kd = 'seq'
        old = store.get(key)
        new = kd if (old is None or old == kd) else 'seq'
        if new != old:
            store[key] = new
            return True
        return False

    def rhs_elem(t, s, e, kind, scope, binds):
        # t[s:e] 是 a, b = x, y / x = a, b / return a, b 這類逗號清單裡的一項：
        # 左邊全是單純名稱時，之後追蹤這些名稱；回傳是否安全
        n = len(t)
        if _encl(t, s) >= 0:
            return False
        st = _stmt_start(t, s)
        end = n
        for j, v in _top_ops(t, e, n):
            if v == ';':
                end = j
                break
            if v in ('=', ':=') or v in _AUG:
                return False
        eq, d = -1, 0
        for j in range(s - 1, st - 1, -1):
            y = t[j]
            if y in (('NAME', 'return'), ('NAME', 'yield')) and d == 0:
                eq = j
                break
            if y[0] != 'OP':
                continue
            if y[1] in _CLOSE:
                d += 1
            elif y[1] in _OPEN:
                d -= 1
            elif d == 0:
                if y[1] == '=':
                    eq = j
                    break
                if y[1] in (':', ':=') or y[1] in _AUG:
                    return False
        if eq < 0:
            return False
        if t[eq][0] == 'NAME':
            if scope is None:
                return False
            binds.append(('f', None, scope, 'seq'))
            return True
        lhs = t[st:eq]
        if lhs and lhs[0][0] == 'NAME' and lhs[0][1] in _THEAD:
            ci = _colon(lhs)
            if ci < 0:
                return False
            lhs = lhs[ci + 1:]
        multi = any(v == ',' for _j, v in _top_ops(t, eq + 1, end))
        for part in _split(lhs, {'='}):
            names = _plain_targets(part)
            if not names:
                return False
            unpack = ('OP', ',') in part or ('OP', '*') in part
            nk = 'seq' if (multi or unpack) else kind
            for nm in names:
                binds.append(('v', scope, nm, nk))
        return True

    def insert_into(t, o, c, s, scope, binds):
        # heappush(h, x) / insort(a, x) / setitem(d, k, x)：模組被放進第一個引數那個容器
        fc = next((j for j, v in _top_ops(t, o + 1, c) if v == ','), c)
        if s < fc:
            return False
        r = t[o + 1:fc]
        if len(r) == 1 and r[0][0] == 'NAME' and recv_ok(r[0][1], scope):
            binds.append(('h', scope, r[0][1], 'seq'))
            return True
        return False

    def callarg(t, o, c, s, kind, scope, binds, depth, star, kwarg, p):
        # 模組（或裝著模組的東西）當成 t[o-1](...) 的引數
        cl = t[o - 1]
        cdot = o >= 2 and t[o - 2] == ('OP', '.')
        kwn = t[s - 2][1] if kwarg else None
        idx = 0 if (star or kwarg) else sum(v == ',' for _j, v in _top_ops(t, o + 1, s))
        if cl[0] == 'NAME' and cl[1] not in _KW and not cdot:
            f = cl[1]
            if f in _RO:
                return True
            if not (kwarg or star):
                if kind == 'dict' and f in _KEYOK:
                    return True
                if kind in ('seq', 'iterv') and f in _SEQWRAP:
                    return flow(t, o - 1, c + 1, _SEQWRAP[f], scope, binds, depth + 1)
                if kind == 'iteri' and f in ('list', 'tuple', 'sorted', 'reversed', 'iter'):
                    return flow(t, o - 1, c + 1, 'iteri', scope, binds, depth + 1)
            if f in udefs:
                bindparams(f, False, idx, kwn, star, kind, binds)
                return True
            if f in uclasses or f in _MUTF or f in rebound:
                return False
            if f in _INSERTF:
                return insert_into(t, o, c, s, scope, binds)
            cbargs(t, o, c, binds)
            if f in _NOMOD:
                return True
            if kwarg or p == ('OP', '**'):
                return flow(t, o - 1, c + 1, 'dict' if f == 'dict' else 'seq', scope, binds, depth + 1)
            if kind == 'dict' and f in _ITERF and f != 'dict':
                return True
            nk = None if star else _callkind(f, kind)
            return flow(t, o - 1, c + 1, nk or 'seq', scope, binds, depth + 1)
        if cl[0] == 'NAME' and cl[1] not in _KW:
            a = cl[1]
            rv = t[o - 3] if o >= 3 else ('', '')
            srv = rv[0] == 'NAME' and rv[1] not in _KW and not (o >= 4 and t[o - 4] == ('OP', '.'))
            if not (kwarg or star):
                if a == 'join' and kind == 'dict':
                    return True
                if a in ('get', 'pop', 'setdefault') and srv:
                    if a == 'setdefault':
                        binds.append(('h', scope, rv[1], 'dict'))
                    return flow(t, o - 3, c + 1, 'mod', scope, binds, depth + 1)
            if a in udefs:
                bindparams(a, True, idx, kwn, star, kind, binds)
                if a in _CADD and srv and recv_ok(rv[1], scope):
                    binds.append(('h', scope, rv[1], 'seq'))
                return True
            if a in _MUTF:
                return False
            if a in _INSERTF and srv and rv[1] in modnames:
                return insert_into(t, o, c, s, scope, binds)
            if a in _CADD:
                if (kwarg or star) and a != 'update':
                    return False
                mk = _CADD[a]
                if mk == 'dict' and not (kwarg or p == ('OP', '**') or kind == 'dict'):
                    mk = 'seq'
                if srv:
                    if recv_ok(rv[1], scope):
                        binds.append(('h', scope, rv[1], mk))
                        return True
                    return False
                ch = _chain_start(t, o - 1)
                at = _attr_target(t[ch:o - 2]) if ch < o - 3 else None
                if at and at[0] not in modnames and at[0] not in imported and \
                        not (ch >= 1 and t[ch - 1] == ('OP', '.')):
                    binds.append(('a', None, at[1], mk))
                    return True
                return False
            cbargs(t, o, c, binds)
            if a in _NOMOD:
                return True
            return flow(t, _chain_start(t, o - 1), c + 1, 'seq', scope, binds, depth + 1)
        if cl == ('OP', ')'):
            o2 = _match_back(t, o - 1)
            if o2 >= 1 and t[o2 - 1] in (('NAME', 'attrgetter'), ('NAME', 'methodcaller')):
                return True
        return False

    def flow(t, s, e, kind, scope, binds, depth):
        # t[s:e] 是一個「可能是模組（或裝著模組的容器）」的運算式；它的用法安全時回傳 True
        n = len(t)
        if depth > 30 or s < 0 or s >= n:
            return False
        while e < n:
            y = t[e]
            if y == ('OP', '['):
                c = _match_fwd(t, e)
                if c >= n:
                    return False
                e, kind = c + 1, ('seq' if kind in ('iterv', 'iteri') else 'mod')
                continue
            if y == ('OP', '('):
                return _access_end(t, s, e, False)
            if y == ('OP', '.') and e + 1 < n and t[e + 1][0] == 'NAME':
                if kind in ('iterv', 'iteri'):
                    kind = 'seq'
                a = t[e + 1][1]
                cm = a in _CMETH and e + 2 < n and t[e + 2] == ('OP', '(')
                if kind == 'mod' and not cm:
                    return _access_end(t, s, e, True)
                if cm:
                    c = _match_fwd(t, e + 2)
                    if c >= n:
                        return False
                    e = c + 1
                    kind = _CMETH[a] or ('seq' if kind == 'mod' else kind)
                    continue
                return _access_end(t, s, e, False)
            break

        p = t[s - 1] if s > 0 else None
        nx = t[e] if e < n else None
        ends = nx is None or nx == ('OP', ';')

        # 條件運算式 a if c else b：整個運算式一起看
        if nx == ('NAME', 'if') and _tdelim(p):
            z = _tern_end(t, e)
            if z > e:
                return flow(t, s, z, kind, scope, binds, depth + 1)
        if p == ('NAME', 'else') and _tafter(nx):
            a = _tern_start(t, s - 1)
            if 0 <= a < s - 1:
                return flow(t, a, e, kind, scope, binds, depth + 1)

        # 比較、成員測試、當成條件
        if p in _CONDP or nx in _CONDN:
            return True

        # 二元運算（a + b、a or b ……）：整個運算式一起追蹤
        if (_isbin(p) and not (p[1] in ('*', '**') and _unpack_star(t, s - 1))) or _isbin(nx):
            a, b = _widen(t, s, e)
            if a <= s and b >= e and (a, b) != (s, e):
                return flow(t, a, b, 'seq', scope, binds, depth + 1)

        # for ... in 運算式
        if p == ('NAME', 'in'):
            if s >= 2 and t[s - 2] == ('NAME', 'not'):
                return True
            fj = _for_of_in(t, s - 1)
            if fj < 0 or kind == 'dict':
                return True
            tg = t[fj + 1:s - 1]
            names = _tnames(tg)
            if names is None:
                return False
            if kind == 'iteri':
                inner = tg
                if inner and inner[0][0] == 'OP' and inner[0][1] in ('(', '[') and \
                        _match_fwd(inner, 0) == len(inner) - 1:
                    inner = inner[1:-1]
                parts = [q for q in _split(inner, {','}) if q]
                if len(parts) >= 2:
                    names = _tnames(parts[-1]) or []
            for nm in names:
                binds.append(('v', scope, nm, 'mod'))
            return True

        if p == ('OP', '='):
            # 指定給單純名稱：之後追蹤這個名稱
            if ends:
                nms = _simple_assign(t, s - 1)
                if nms is not None:
                    for nm in nms:
                        binds.append(('v', scope, nm, kind))
                    return True
                j = s - 2
                if j >= 1 and t[j] == ('OP', ']'):
                    o = _match_back(t, j)
                    if o >= 1 and t[o - 1][0] == 'NAME' and t[o - 1][1] not in _KW and \
                            (o - 1 == 0 or t[o - 2] in (('OP', ';'), ('OP', ':'))):
                        binds.append(('h', scope, t[o - 1][1], 'dict'))
                        return True
                # 指定給屬性（self.x = 模組、self.tbl[k] = 模組）：之後追蹤這個屬性名稱
                lhs = t[(_stmt_start(t, s)):s - 1]
                if lhs and lhs[0][0] == 'NAME' and lhs[0][1] in _THEAD:
                    ci = _colon(lhs)
                    lhs = lhs[ci + 1:] if ci >= 0 else []
                at = _attr_target(lhs)
                if at:
                    if at[0] in modnames or at[0] in imported:
                        return False
                    binds.append(('a', None, at[1], 'dict' if at[2] else kind))
                    return True
                # 拆包指定（a, b = x）
                return rhs_elem(t, s, e, kind, scope, binds)
            # def 參數的預設值
            if nx in (('OP', ','), ('OP', ')')) and s >= 3 and t[s - 2][0] == 'NAME':
                o = _encl(t, s)
                if o >= 2 and t[o] == ('OP', '(') and t[o - 1][0] == 'NAME' and \
                        t[o - 2] == _DEFK and t[s - 3][0] == 'OP' and \
                        t[s - 3][1] in ('(', ',', '*'):
                    binds.append(('v', t[o - 1][1], t[s - 2][1], kind))
                    return True

        # 從函式回傳（return / yield / yield from）：之後追蹤呼叫這個函式的結果
        yfrom = p == ('NAME', 'from') and s >= 2 and t[s - 2] == ('NAME', 'yield')
        if ends and (p in (('NAME', 'return'), ('NAME', 'yield')) or yfrom):
            if scope is None:
                return False
            binds.append(('f', None, scope, kind if p == ('NAME', 'return') else 'seq'))
            return True

        # 沒有括號的逗號清單：a, b = x, y / x = a, b / return a, b
        if p in (('OP', '='), ('OP', ','), ('NAME', 'return'), ('NAME', 'yield')) and \
                nx in (None, ('OP', ','), ('OP', ';')) and _encl(t, s) < 0:
            return rhs_elem(t, s, e, kind, scope, binds)

        o = _encl(t, s)
        if o >= 0:
            c = _match_fwd(t, o)
            if c >= n:
                return False
            star = p in (('OP', '*'), ('OP', '**')) and s >= 2 and \
                (s - 2 == o or t[s - 2] == ('OP', ','))
            if _litopen(t, o):
                # 表格常值裡的一項（含 *x、**x 展開）：整個表格一起追蹤
                isd = t[o][1] == '{' and any(v == ':' for _j, v in _top_ops(t, o + 1, c))
                okp = s - 1 == o or p == ('OP', ',') or (isd and p == ('OP', ':')) or star
                okn = e == c or nx == ('OP', ',') or nx == ('NAME', 'for') or \
                    (isd and nx == ('OP', ':'))
                if okp and okn:
                    if isd and p == ('OP', ':'):
                        nk = 'dict'
                    elif p == ('OP', '**'):
                        nk = 'dict' if kind == 'dict' else 'seq'
                    else:
                        nk = 'seq'
                    return flow(t, o, c + 1, nk, scope, binds, depth + 1)
            elif t[o] == ('OP', '(') and o >= 1:
                kwarg = p == ('OP', '=') and s >= 3 and t[s - 2][0] == 'NAME' and \
                    (s - 3 == o or t[s - 3] == ('OP', ','))
                okp = s - 1 == o or p == ('OP', ',') or star or kwarg
                if okp and (e == c or nx == ('OP', ',')):
                    # 當成函式引數
                    return callarg(t, o, c, s, kind, scope, binds, depth, star, kwarg, p)
                if okp and not kwarg and nx == ('NAME', 'for'):
                    # 產生器運算式當成唯一的引數：f(x for x in ...)
                    return callarg(t, o, c, s, 'seq', scope, binds, depth, False, False, p)
            elif t[o] == ('OP', '[') and s - 1 == o and e == c:
                # 只拿來當索引鍵（d[模組]）
                return True

        return p is None or not (p[0] in ('OP', 'NAME') and p[1] in _VALPREV)

    def run(flag):
        changed = False
        for li, (_ind, t, _f) in enumerate(lines):
            if t[0] in _IMPK:
                continue
            imps = _impflags(t)
            n = len(t)
            for k, y in enumerate(t):
                if y[0] != 'NAME' or y[1] in _KW or imps[k]:
                    continue
                pv = t[k - 1] if k else ('', '')
                if pv in (_DEFK, ('NAME', 'class')):
                    continue
                nm = y[1]
                scope = tscope(li, k)
                nxk = t[k + 1] if k + 1 < n else ('', '')
                binds, ok = [], True
                if pv == ('OP', '.'):
                    # 存過模組的屬性（self.x 之類）
                    if nm not in attrk:
                        continue
                    s0 = _chain_start(t, k)
                    if s0 == k or t[s0][0] != 'NAME' or t[s0][1] in modnames or \
                            t[s0][1] in imported:
                        continue
                    if _stmt_target(t, s0):
                        tr = _trailers(t, k + 1)
                        if tr and tr != ['['] and flag:
                            bad(_M_MODW + nm)
                        continue
                    ok = flow(t, s0, k + 1, attrk[nm], scope, binds, 0)
                else:
                    kind = look(scope, nm)
                    if kind is None:
                        if nm in modfn and nxk == ('OP', '('):
                            c = _match_fwd(t, k + 1)
                            ok = c >= n or flow(t, k, c + 1, modfn[nm], scope, binds, 0)
                    else:
                        if pv[0] == 'OP' and pv[1] in ('(', ',') and nxk == ('OP', '='):
                            continue
                        if isparam(t, li, k):
                            continue
                        if pv == ('NAME', 'as') or nxk == ('OP', ':=') or _stmt_target(t, k) or \
                                _for_target(t, k):
                            tr = _trailers(t, k + 1)
                            if tr and not (tr == ['['] and nm not in modnames) and flag:
                                bad(_M_MODW + nm)
                            continue
                        ok = flow(t, k, k + 1, kind, scope, binds, 0)
                if not ok and flag:
                    bad(_M_MODV + nm)
                for tag, bs, bn, kd in binds:
                    if tag == 'f':
                        store, key = modfn, bn
                    elif tag == 'a':
                        store, key = attrk, bn
                    else:
                        store = modish
                        key = (bs, bn) if (tag == 'v' or bs is None or (bs, bn) in localb) else (None, bn)
                    changed = merge(store, key, kd) or changed
        return changed

    for _r in range(20):
        if not run(False):
            break
    run(True)
    return {key[1] for key in modish} | set(modfn)


# ================================================================ 主要檢查
def _badmod(segs):
    return segs[0] not in _ALLOWED or any(p.startswith('_') or p in _DMODS for p in segs)


def _scan(code, func_name, bad):
    # (6) 能解析，且最外層定義了 func_name
    lines, strs, err = _lex(code, False)
    stmts = []
    cerr = _check(lines, stmts)
    err = err or cerr
    if err:
        bad('cannot parse the code (' + err + ')')

    def top_def(t):
        s, isdef = _isdefline(t)
        return isdef and len(s) > 1 and s[1] == ('NAME', func_name)
    if not any(ind == 0 and top_def(t) for ind, t, _f in lines):
        bad('missing required top-level function: ' + func_name)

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
                    bad('unsupported import: ' + mn)
                imported.add(al)
                modnames.add(al)
        elif w == 'from':
            names = [x[1] for x in s]
            if 'import' not in names:
                continue
            k = names.index('import')
            mn = ''.join(names[1:k])
            if not mn or mn.startswith('.') or _badmod(mn.split('.')):
                bad('unsupported import: ' + (mn or '.'))
            for part in _split([x for x in s[k + 1:] if x not in (('OP', '('), ('OP', ')'))], {','}):
                ns = [x[1] for x in part]
                if not ns:
                    continue
                nm = ns[0]
                al = ns[-1] if 'as' in ns else nm
                if nm != '*' and (nm.startswith('_') or nm in _DMODS):
                    bad('unsupported name imported from a module: ' + nm)
                if nm in _SENS and al != nm:
                    bad('imports a restricted feature under an alias: ' + nm)
                imported.add(al)

    # 追蹤 decimal 全域 context 的別名，以及引入的模組、類別的別名
    for _r in range(6):
        before = len(ctxal) + len(aliases)
        for kind, s in stmts:
            if kind != 'S' or not s or s[0] in _IMPK:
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

    # (5) 引入的模組被當成值時，追蹤它流到哪裡（放進表格、迴圈取出、交給函式後仍不准被改動）
    modset = _modflow(lines, modnames, bad, imported)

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
                    bad('modifies a class attribute through type(...), which can change an imported or built-in class')
            if x[1] in ctxal and nx in ('.', '['):
                bad(_M_CTX)
            elif (x[1] in imported or x[1] in aliases or x[1] in _BTYPES) and \
                    (nx in ('.', '[') or (dele and x[1] in imported and nx in ('', ','))):
                bad(_M_MODW + x[1])

    for kind, s in stmts:
        if kind != 'S' or not s:
            continue
        if s[0] == ('NAME', 'del'):
            tgt(s[1:], True)
            continue
        if s[0] in _IMPK:
            continue
        for p in _split(s, {'='})[:-1]:
            ci = _colon(p)
            tgt(p[:ci] if ci >= 0 else p, False)
        aparts = _split(s, _AUG)
        if len(aparts) > 1:
            tgt(aparts[0], False)

    # for ... in / with ... as / except ... as 的目標
    for _ind, t, _f in lines:
        isimp = t[0] in _IMPK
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
        dp = 1 if s[0] == _ASYNC else 0
        if len(s) <= dp or s[dp] != _DEFK:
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
                    bad('a string type annotation contains executable content that can be evaluated indirectly')
            idx = j

    # 逐一檢查每個名稱 token（一般程式碼與 f-string 內的運算式）
    seqs = []
    for _i, t, f in lines:
        seqs.append((t, _isdefline(t)[1], False))
        seqs.append((f, False, True))
    constfmt = _constfmt(lines)
    constdict = _constdict(lines)
    dpat = r'\{[\s\S]*?(__|' + '|'.join(sorted(_DANGER)) + ')'
    dc = (_DEFK, ('NAME', 'class'))
    for t, isdef, isfs in seqs:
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
                bad('name uses Unicode compatibility characters that Python normalizes: ' + val)
            if '__' in val and not ownname:
                bad('uses a name or attribute containing a double underscore: ' + val)
            if val in ('global', 'nonlocal'):
                bad('uses global / nonlocal')
            if val in _BANNED and not dotted and not ownname and \
                    not (prev[0] == 'OP' and prev[1] in ('(', ',') and nxt == '='):
                bad('unsupported built-in: ' + val)
            if val in ('Formatter', 'get_type_hints', 'ForwardRef', 'setcontext'):
                bad('uses a feature that can reach attributes or change global settings indirectly: ' + val)
            if val == 'chr' and nxt == '(' and k + 3 < n and t[k + 2][0] == 'NUM' and \
                    t[k + 3] == ('OP', ')') and \
                    t[k + 2][1].lower().replace('_', '') in ('95', '0x5f', '0o137', '0b1011111'):
                bad('builds an underscore with chr, which can assemble a double-underscore name')

            # (4) operator.attrgetter / methodcaller：只准直接用固定字串呼叫
            if val in ('attrgetter', 'methodcaller'):
                if nxt == '(':
                    c = _match_fwd(t, k + 1)
                    parts = _split(t[k + 2:c], {','})
                    if val == 'methodcaller':
                        parts = parts[:1]
                    for p in parts:
                        if not p or any(y[0] != 'STR' or _isf(y) for y in p):
                            bad('calls ' + val + ' with a non-constant string, which can reach attributes indirectly')
                        else:
                            joined = _strval(p)
                            if joined is None or '__' in joined or 'format' in joined or \
                                    any(w in joined for w in _DANGER):
                                bad('uses a string to reach a double-underscore or internal attribute (' + val + ')')
                elif not isimp and not ownname:
                    bad('uses ' + val + ' indirectly (not called directly with a constant string), which can reach attributes through a string')

            if val == 'make_dataclass' and nxt == '(':
                c = _match_fwd(t, k + 1)
                for y in t[k + 2:c]:
                    if y[0] == 'STR':
                        sv = None if _isf(y) else _strval([y])
                        if sv is None or '__' in sv:
                            bad('creates a field with a double-underscore name from a string (make_dataclass)')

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
                                               r[1] in _BTYPES or r[1] in modnames or
                                               r[1] in modset):
                            bad('applies a modifying feature to an imported or built-in class or function: ' + val)

            # (5) decimal 全域 context：不准把它（或取得它的函式）傳到別處
            if val == 'getcontext' and not isimp and not ownname:
                if nxt == '(':
                    c = _match_fwd(t, k + 1)
                    if _ctx_escape(t, _chain_start(t, k), c + 1):
                        bad(_M_ESC)
                else:
                    bad('reaches getcontext indirectly, which can change a global setting (the global decimal context)')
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
                    bad('accesses a restricted internal attribute: ' + val)
                if val in _GDANGER:
                    bad('accesses a restricted module attribute: ' + val)
                j = k - 2
                while j >= 2 and t[j][0] == 'NAME' and t[j - 1] == ('OP', '.'):
                    j -= 2
                root = t[j] if j >= 0 else ('', '')
                if root[0] == 'NAME' and (root[1] in imported or root[1] in aliases):
                    if val.startswith('_') or val in _DMODS:
                        bad('accesses a private or restricted attribute of an imported module: ' + root[1] + '.' + val)
                    if val == 'register' and nxt == '(':
                        bad('modifies an imported class (register): ' + root[1])
                if val == 'register' and nxt == '(' and k >= 3 and t[k - 2] == ('OP', ')'):
                    o = _match_back(t, k - 2)
                    if o >= 1 and t[o - 1] == ('NAME', 'type'):
                        bad('modifies an imported class (register): type(...)')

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
                            bad('calls ' + val + ' with a format string decided at run time, which can reach attributes indirectly')
                        elif _fmt_danger(pieces, dpat):
                            bad(_M_FMT)
                    elif base[0] == 'NAME' and base[1] in constfmt and \
                            not (k >= 3 and t[k - 3] == ('OP', '.')):
                        if _fmt_danger(constfmt[base[1]], dpat):
                            bad(_M_FMT)
                    else:
                        src = None
                        if base[0] == 'OP' and base[1] in (']', ')') and constdict:
                            src = _cdsrc(t, k - 2, constdict)
                        if src is None:
                            bad('calls ' + val + ' with a non-constant string, which can reach attributes indirectly')
                        elif any(_fmt_danger(p, dpat) for p in src):
                            bad(_M_FMT)

                if val in ('clear_flags', 'clear_traps') and \
                        (_ctxroot(t, k - 2, ctxal) or _hasctx(t[:k], ctxal)):
                    bad(_M_CTX)
                if val in _DMUT and k >= 2 and t[k - 2][0] == 'NAME' and \
                        t[k - 2][1] in ('traps', 'flags') and _ctxroot(t, k - 2, ctxal):
                    bad(_M_CTX)
                if val in ('traps', 'flags') and _ctxroot(t, k - 2, ctxal):
                    nx2 = t[k + 1] if k + 1 < n else None
                    if nx2 is None or not (nx2[0] == 'OP' and nx2[1] in ('[', '.')):
                        bad('passes the settings table of the global decimal context elsewhere, which can change a global setting indirectly')

            # (5) f-string 運算式裡把引入的模組本身當成值（一般程式碼由 _modflow 追蹤）
            if isfs and val in modnames and not dotted and nxt != '.' and not isimp and \
                    prev[0] in ('OP', 'NAME') and prev[1] in _VALPREV:
                kwarg = nxt == '=' and prev[1] in ('(', ',')
                param = isdef and prev[1] in ('(', ',', '*', '**') and nxt in (')', ',', ':', '=')
                if not (kwarg or param):
                    bad(_M_MODV + val)

    # (4) 字串用跳脫字元拼出底線
    for body, pre in strs:
        if 'r' not in pre and re.search(r'\\(x5f|137|u005f|U0000005f|N\{LOW LINE\}|N\{SPACING UNDERSCORE\})', body, re.I):
            bad('spells an underscore with an escape sequence, which can assemble a double-underscore name')


def scan_code(code: str, func_name: str) -> list[str]:
    v = []

    def bad(msg):
        if msg not in v:
            v.append(msg)

    if not isinstance(code, str) or not isinstance(func_name, str):
        return ['invalid input: code and func_name must both be strings']
    try:
        _scan(code, func_name, bad)
    except RecursionError:
        bad('the code is nested too deeply to finish the static check')
    except Exception:
        bad('the static check failed, so the code cannot be confirmed safe')
    return [str(m) for m in v]

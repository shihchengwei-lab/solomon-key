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
          'zipimport', 'pkgutil', 'warnings', 'traceback', 'copyreg', 'weakref', 'threading',
          'bltns', 'annotationlib', 'random', 'FunctionType', 'CodeType', 'LambdaType',
          'MethodType', 'FrameType', 'TracebackType', 'ModuleType'}
_CTX = {'getcontext', 'setcontext', 'DefaultContext', 'BasicContext', 'ExtendedContext'}
_CTXMUT = {'update', 'clear', 'pop', 'popitem', 'setdefault', 'clear_flags', 'clear_traps'}
_BTYPES = {'int', 'float', 'str', 'bytes', 'bool', 'list', 'dict', 'set', 'frozenset',
           'tuple', 'object', 'type', 'complex', 'range', 'slice', 'property',
           'staticmethod', 'classmethod', 'super', 'Exception', 'BaseException'}
_FLAGNAMES = {'Formatter', 'get_type_hints', 'ForwardRef', 'setcontext',
              'evaluate_forward_ref', 'clear_overloads', 'global_enum'}
_SINKS = {'attrgetter', 'methodcaller'}
_MODDEC = {'dataclass', 'total_ordering', 'final', 'no_type_check', 'update_wrapper', 'wraps',
           'dataclass_transform', 'runtime_checkable', 'override'}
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
_BINP = {'+', '-', '*', '/', '//', '%', '**', '@', '|', '&', '^', '<<', '>>', '==', '!=',
         '<', '>', '<=', '>=', '=', ':=', '.', '~'} | _AUG
_BINONLY = {'/', '//', '%', '@', '|', '&', '^', '<<', '>>', '==', '!=', '<', '>', '<=', '>=',
            '=', ':=', '.', '->'} | _AUG
_COMPAT = ((0xAA, 0xAA), (0xB2, 0xB3), (0xB5, 0xB5), (0xB9, 0xBA), (0xBC, 0xBE),
           (0x132, 0x133), (0x13F, 0x140), (0x149, 0x149), (0x17F, 0x17F),
           (0x1C4, 0x1CC), (0x1F1, 0x1F3), (0x2B0, 0x2B8), (0x2E0, 0x2E4), (0x37A, 0x37A),
           (0x1D2C, 0x1D6A), (0x1D78, 0x1D78), (0x1D9B, 0x1DBF), (0x1E9A, 0x1E9B),
           (0x2070, 0x218F), (0x2460, 0x24FF), (0x2C7C, 0x2C7D), (0x2D6F, 0x2D6F),
           (0x3200, 0x33FF), (0xA69C, 0xA69D), (0xA770, 0xA770), (0xA7F2, 0xA7F4),
           (0xA7F8, 0xA7F9), (0xAB5C, 0xAB5F), (0xAB69, 0xAB69),
           (0xFB00, 0xFB4F), (0xFE30, 0xFE4F), (0xFF00, 0xFFEF),
           (0x10780, 0x107BF), (0x1D400, 0x1D7FF), (0x1E030, 0x1E08F))
_OPEN = ('(', '[', '{')
_CLOSE = (')', ']', '}')
_ANNOK = re.compile(r"""[\w\s.\[\],|'"]*""")


def _compat(o):
    for a, b in _COMPAT:
        if a <= o <= b:
            return True
    return False


def _strend(src, k, qq):
    n = len(src)
    while True:
        if k >= n or (len(qq) == 1 and src[k] in '\r\n'):
            return k, '字串沒有結束'
        if src[k] == '\\':
            k += 2
            continue
        if src.startswith(qq, k):
            return k, None
        k += 1


def _fexpr(src, k, exprs, qq):
    n, d, s = len(src), 0, k
    while k < n:
        c = src[k]
        if c in ('"', "'"):
            pre = ''
            for pl in (2, 1):
                if k - pl >= s:
                    cand = src[k - pl:k]
                    before = src[k - pl - 1] if k - pl - 1 >= s else ' '
                    if cand.lower() in _PRE and not (before.isalnum() or before == '_'):
                        pre = cand.lower()
                        break
            q2 = c * 3 if src.startswith(c * 3, k) else c
            if 'f' in pre or 't' in pre:
                e, _x, er = _fscan(src, k + len(q2), q2, 'r' in pre)
            else:
                e, er = _strend(src, k + len(q2), q2)
            if er:
                return e, er
            k = e + len(q2)
            continue
        if c in '([{':
            d += 1
        elif c in ')]':
            d -= 1
        elif c == '}':
            if d > 0:
                d -= 1
            else:
                exprs.append((s, k))
                return k + 1, None
        elif d == 0 and (c == ':' or (c == '!' and src[k + 1:k + 2] != '=')):
            exprs.append((s, k))
            if c == '!':
                k += 1
                while k < n and src[k] not in ':}':
                    k += 1
                if k >= n:
                    break
                if src[k] == '}':
                    return k + 1, None
            k += 1
            while k < n:
                if src.startswith(qq, k) or (len(qq) == 1 and src[k] in '\r\n'):
                    return k, '字串沒有結束'
                if src[k] == '{':
                    k, er = _fexpr(src, k + 1, exprs, qq)
                    if er:
                        return k, er
                    continue
                if src[k] == '}':
                    return k + 1, None
                k += 1
            break
        k += 1
    return k, '字串沒有結束'


def _fscan(src, k, qq, raw):
    n, exprs = len(src), []
    while True:
        if k >= n or (len(qq) == 1 and src[k] in '\r\n'):
            return k, exprs, '字串沒有結束'
        c = src[k]
        if c == '\\':
            if not raw and src.startswith('N{', k + 1):
                e = src.find('}', k)
                k = e + 1 if e >= 0 else n
                continue
            k += 1 if src[k + 1:k + 2] in ('{', '}') else 2
            continue
        if src.startswith(qq, k):
            return k, exprs, None
        if c == '{':
            if src.startswith('{{', k):
                k += 2
                continue
            k, er = _fexpr(src, k + 1, exprs, qq)
            if er:
                return k, exprs, er
            continue
        k += 1


def _adj(t, ops):
    for a, b in zip(t, t[1:]):
        an = a[0] == 'NAME' and a[1] not in _KW and a[1] not in _SOFT
        bn = b[0] == 'NAME' and b[1] not in _KW and b[1] not in _SOFT
        bv = bn or b[0] in ('NUM', 'STR')
        if (an and bv) or (a[0] in ('NUM', 'STR') and bn) or \
                (a[0] == 'NUM' and b[0] in ('NUM', 'STR')) or (a[0] == 'STR' and b[0] == 'NUM') or \
                (a[0] == 'OP' and a[1] in _CLOSE and bv):
            return '兩個項目之間缺少運算子'
        if ops and a[0] == 'OP' and b[0] == 'OP' and a[1] in _BINP and b[1] in _BINONLY:
            return '運算子連續出現（' + a[1] + ' ' + b[1] + '）'
    return None


def _lex(src, lenient):
    lines, strs = [], []
    toks, ftoks = [], []
    st = [0, 0]
    brs = []
    i, n, bol, err = 0, len(src), True, None

    def add(kind, val, extra=None):
        if not toks:
            st[0] = st[1]
        toks.append((kind, val) if extra is None else (kind, val, extra))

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
            if 'f' in pre or 't' in pre:
                k, exprs, e2 = _fscan(src, j, q, 'r' in pre)
            else:
                k, e2 = _strend(src, j, q)
                exprs = []
            if e2:
                if not lenient:
                    err = e2
                break
            body = src[j:k]
            i = k + len(q)
            add('STR', body, pre)
            strs.append((body, pre))
            for a, b in exprs:
                seg = src[a:b]
                if not seg.strip():
                    if not lenient:
                        err = 'f 字串裡有空的運算式'
                    continue
                sub, ss, se = _lex(seg, lenient)
                if se and not lenient:
                    err = 'f 字串裡的運算式有誤（' + se + '）'
                for ln in sub:
                    ftoks.extend(ln[1])
                    ftoks.extend(ln[2])
                    if not lenient:
                        e3 = _adj(ln[1], True)
                        if e3:
                            err = 'f 字串裡的運算式有誤（' + e3 + '）'
                strs.extend(ss)
            if err:
                break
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


def _cstart(t, k):
    j = k
    while j >= 2 and t[j - 1] == ('OP', '.'):
        j -= 2
        while t[j][0] == 'OP' and t[j][1] in (')', ']'):
            d, m = 0, j
            while m >= 0:
                if t[m][0] == 'OP' and t[m][1] in _CLOSE:
                    d += 1
                elif t[m][0] == 'OP' and t[m][1] in _OPEN:
                    d -= 1
                    if d == 0:
                        break
                m -= 1
            if m <= 0:
                return 0
            p = t[m - 1]
            if (p[0] in ('NAME', 'STR', 'NUM') and p[1] not in _KW) or \
                    (p[0] == 'OP' and p[1] in (')', ']')):
                j = m - 1
            else:
                return m
    return j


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
            eq = _split(s, {'='})
            if len(eq) > 1 and any(not p for p in eq):
                return '等號旁邊缺少內容'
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
        isimp = t[0] in (('NAME', 'import'), ('NAME', 'from'))
        e = _adj(t, not isimp)
        if e:
            return e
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

    imported, ctxal, modnames = set(), set(), set()
    impmod, sinkal = {}, {}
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
                modnames.add(al)
                impmod[al] = mn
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
                impmod[al] = mn + '.' + nm
                if nm in _SINKS and al != nm:
                    sinkal[al] = nm
                if nm == 'abc' and mn == 'collections':
                    modnames.add(al)
        else:
            parts = _split(s, {'='})
            if len(parts) > 1:
                rhs = parts[-1]
                vals = {x[1] for x in rhs}
                hit = any(x[0] == 'NAME' and x[1] in _CTX for x in rhs) or \
                    (bool(rhs) and rhs[0][0] == 'NAME' and rhs[0][1] in ctxal)
                if hit and not (vals & {'copy', 'localcontext', 'Context'}):
                    for p in parts[:-1]:
                        if p and p[0][0] == 'NAME' and (len(p) == 1 or p[1] == ('OP', ':')):
                            ctxal.add(p[0][1])

    assigns = {}
    for kind, s in stmts:
        if kind != 'S' or not s or s[0][0] != 'NAME' or s[0][1] in _KW:
            continue
        parts = _split(s, {'='})
        for p in parts[:-1]:
            if len(p) == 1 and p[0][0] == 'NAME':
                assigns.setdefault(p[0][1], []).append(parts[-1])

    def chainok(r):
        if not r or len(r) % 2 == 0 or r[0][0] != 'NAME' or r[0][1] not in imported:
            return False
        for i, y in enumerate(r):
            if (i % 2 == 0 and y[0] != 'NAME') or (i % 2 == 1 and y != ('OP', '.')):
                return False
        return len(r) == 1 or r[-1][1][:1].isupper()

    clsal = set()
    for nm, rl in assigns.items():
        if all(chainok(r) for r in rl):
            clsal.add(nm)

    def tgt(seq, dele):
        d, stk, m = 0, [], len(seq)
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
            nx = seq[k + 1][1] if k + 1 < m else ''
            if k + 1 < m and seq[k + 1] == ('OP', ')'):
                j = k + 1
                while j < m and seq[j] == ('OP', ')'):
                    j += 1
                nx = seq[j][1] if j < m else ''
            if x[1] in _CTX:
                bad('改動了全域設定（decimal 的全域 context）')
                continue
            if k and seq[k - 1] == ('OP', '.'):
                continue
            if x[1] == 'type' and nx == '(' and k + 2 < m and seq[k + 2][0] == 'NAME' and \
                    (seq[k + 2][1] in imported or seq[k + 2][1] in clsal or seq[k + 2][1] in _BTYPES):
                dd, j = 0, k + 1
                while j < m:
                    if seq[j][0] == 'OP' and seq[j][1] in _OPEN:
                        dd += 1
                    elif seq[j][0] == 'OP' and seq[j][1] in _CLOSE:
                        dd -= 1
                        if dd == 0:
                            break
                    j += 1
                if j + 1 < m and seq[j + 1] in (('OP', '.'), ('OP', '[')):
                    bad('修改、刪除或增減了引入的模組、類別或其屬性：type(' + seq[k + 2][1] + ')')
                continue
            if x[1] in ctxal and nx in ('.', '[', '('):
                bad('改動了全域設定（decimal 的全域 context）')
            elif (x[1] in imported or x[1] in _BTYPES or x[1] in clsal) and \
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

    bound = set()

    def ann(x):
        if (len(x) > 2 and ('f' in x[2] or 't' in x[2])) or '__' in x[1] or \
                not _ANNOK.fullmatch(x[1]):
            bad('型別註記字串含有可執行的內容，可能在讀取註記時被執行：' + x[1][:40])

    for kind, s in stmts:
        if kind == 'H':
            dp = 1 if s and s[0] == ('NAME', 'async') else 0
            if len(s) > dp and s[dp] == ('NAME', 'def'):
                dd = 0
                for k, x in enumerate(s):
                    if x[0] == 'OP' and x[1] in _OPEN:
                        dd += 1
                        continue
                    if x[0] == 'OP' and x[1] in _CLOSE:
                        dd -= 1
                        continue
                    if not k:
                        continue
                    p1 = s[k - 1]
                    if x[0] == 'NAME' and dd == 1 and p1[0] == 'OP' and p1[1] in ('(', ',', '*', '**'):
                        bound.add(x[1])
                    if x[0] != 'STR':
                        continue
                    if p1 == ('OP', '->') and dd == 0:
                        ann(x)
                    elif p1 == ('OP', ':') and dd == 1 and k >= 3 and s[k - 2][0] == 'NAME' and \
                            s[k - 3][0] == 'OP' and s[k - 3][1] in ('(', ',', '*', '**'):
                        ann(x)
        elif kind == 'S' and s and not (s[0][0] == 'NAME' and s[0][1] in _KW):
            ci = _colon(s)
            if 0 < ci < len(s) - 1 and s[ci + 1][0] == 'STR':
                ann(s[ci + 1])

    for _i, t, _f in lines:
        if t and t[0] in (('NAME', 'import'), ('NAME', 'from')):
            continue
        for k, x in enumerate(t):
            if x == ('NAME', 'for'):
                d = 0
                for y in t[k + 1:]:
                    if y[0] == 'OP' and y[1] in _OPEN:
                        d += 1
                    elif y[0] == 'OP' and y[1] in _CLOSE:
                        d -= 1
                        if d < 0:
                            break
                    elif d == 0 and y == ('NAME', 'in'):
                        break
                    elif y[0] == 'NAME':
                        bound.add(y[1])
            if x[0] != 'NAME':
                continue
            nx = t[k + 1] if k + 1 < len(t) else ('', '')
            pv = t[k - 1] if k else ('', '')
            if (nx[0] == 'OP' and (nx[1] in ('=', ':=') or nx[1] in _AUG)) or \
                    pv in (('NAME', 'as'), ('NAME', 'for'), ('NAME', 'lambda'), ('NAME', 'def'),
                           ('NAME', 'class'), ('NAME', 'global'), ('NAME', 'nonlocal')):
                bound.add(x[1])

    seqs = []
    for _i, t, f in lines:
        seqs.append((t, bool(t) and t[0] in (('NAME', 'import'), ('NAME', 'from'))))
        seqs.append((f, False))
    dpat = r'\{[^{}]*(__|' + '|'.join(sorted(_DANGER)) + ')'
    for t, isimp in seqs:
        n = len(t)
        for k, x in enumerate(t):
            if x[0] != 'NAME':
                continue
            val = x[1]
            prev = t[k - 1] if k else ('', '')
            nxt = t[k + 1][1] if k + 1 < n else ''
            isdef = prev in (('NAME', 'def'), ('NAME', 'class'))
            if any(ord(ch) > 127 and _compat(ord(ch)) for ch in val):
                bad('名稱使用了會被正規化的 Unicode 相容字元：' + val)
            if '__' in val and not isdef:
                bad('使用了含連續兩個底線的名稱或屬性：' + val)
            if val in ('global', 'nonlocal'):
                bad('使用了 global / nonlocal')
            if val in _BANNED and prev != ('OP', '.') and not isdef and \
                    not (prev[0] == 'OP' and prev[1] in ('(', ',') and nxt == '='):
                bad('使用了禁止的內建功能：' + val)
            if val in _FLAGNAMES:
                bad('使用了可間接取得屬性或改動全域設定的功能：' + val)
            if val in _DANGER and not isdef:
                bad('存取了危險的內部屬性：' + val)
            if val == 'chr' and nxt == '(' and k + 3 < n and t[k + 2][0] == 'NUM' and \
                    t[k + 3] == ('OP', ')') and \
                    t[k + 2][1].lower().replace('_', '') in ('95', '0x5f', '0o137', '0b1011111'):
                bad('用 chr 組出底線，疑似間接組出雙底線名稱')
            sink = sinkal.get(val, val)
            if sink in _SINKS and not isimp and not isdef:
                if nxt != '(':
                    bad('間接使用 ' + sink + '（沒有直接以固定字串呼叫），可能藉字串間接取得屬性')
                else:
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
                    if sink == 'methodcaller':
                        parts = parts[:1]
                    for p in parts:
                        if not p or any(y[0] != 'STR' for y in p) or \
                                any(len(y) > 2 and ('f' in y[2] or 't' in y[2]) for y in p):
                            bad('用非固定字串呼叫 ' + sink + '，可能藉字串間接取得屬性')
                        else:
                            joined = ''.join(y[1] for y in p)
                            if '__' in joined or any(w in joined for w in _DANGER):
                                bad('用字串間接取得雙底線或內部屬性（' + sink + '）')
            if val in _MODDEC and nxt == '(' and not isdef and not isimp:
                groups, p = [], k + 1
                while p < n and t[p] == ('OP', '('):
                    dd, q = 0, p
                    while q < n:
                        if t[q][0] == 'OP' and t[q][1] in _OPEN:
                            dd += 1
                        elif t[q][0] == 'OP' and t[q][1] in _CLOSE:
                            dd -= 1
                            if dd == 0:
                                break
                        q += 1
                    groups.append(t[p + 1:q])
                    p = q + 1
                for g in groups[1 if val == 'wraps' else 0:]:
                    a0 = _split(g, {','})[0]
                    if a0 and len(a0) % 2 == 1 and a0[0][0] == 'NAME' and \
                            (a0[0][1] in imported or a0[0][1] in _BTYPES or a0[0][1] in clsal) and \
                            all((i % 2 == 0 and y[0] == 'NAME') or (i % 2 == 1 and y == ('OP', '.'))
                                for i, y in enumerate(a0)):
                        bad('用裝飾器或包裝函式改動了引入的模組、類別或其屬性：' +
                            ''.join(y[1] for y in a0))
            if val in modnames and val not in bound and not isimp and \
                    prev != ('OP', '.') and nxt != '.':
                bad('把引入的模組當成一般的值使用（指派、傳遞或放進容器），可能藉此修改模組：' + val)
            if prev == ('OP', '.'):
                j = k - 2
                while j >= 2 and t[j][0] == 'NAME' and t[j - 1] == ('OP', '.'):
                    j -= 2
                root = t[j] if j >= 0 else ('', '')
                if root[0] == 'NAME' and root[1] in imported:
                    if val.startswith('_') or val in _DMODS:
                        bad('存取了引入模組的私有或危險屬性：' + root[1] + '.' + val)
                    if val == 'register' and nxt == '(':
                        bad('修改了引入的類別（register）：' + root[1])
                    if val in _BANNED and not (val == 'compile' and
                                               impmod.get(root[1], '').split('.')[0] == 're'):
                        bad('使用了禁止的內建功能：' + root[1] + '.' + val)
                    if val == 'purge' and nxt == '(':
                        bad('改動了引入模組的內部狀態：' + root[1] + '.' + val)
                if val in ('format', 'format_map'):
                    j = k - 2
                    run = []
                    while j >= 0 and t[j][0] == 'STR':
                        run.append(t[j])
                        j -= 1
                    if run:
                        if any(len(y) > 2 and ('f' in y[2] or 't' in y[2]) for y in run):
                            bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                        elif re.search(dpat, ''.join(y[1] for y in reversed(run))):
                            bad('用格式字串間接取得雙底線或內部屬性')
                    elif nxt in ('(', '', ')', ',', ']', '}', ';'):
                        bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                if val in ('clear_flags', 'clear_traps') and \
                        any(y[0] == 'NAME' and (y[1] in _CTX or y[1] in ctxal) for y in t[:k]):
                    bad('改動了全域設定（decimal 的全域 context）')
                if val in _CTXMUT and nxt == '(':
                    sp = _cstart(t, k)
                    if any(y[0] == 'NAME' and (y[1] in _CTX or y[1] in ctxal) for y in t[sp:k]):
                        bad('改動了全域設定（decimal 的全域 context）')

    for body, pre in strs:
        if 'r' not in pre and re.search(r'\\(x5f|137|u005f|U0000005f|N\{LOW LINE\})', body, re.I):
            bad('字串用跳脫字元拼出底線，疑似間接組出雙底線名稱')
    return v
```

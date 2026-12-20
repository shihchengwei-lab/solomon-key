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
          'bltns', 'time', 'posixpath', 'genericpath', 'contextvars', 'sre_compile',
          'sre_parse', 'sre_constants'}
_CTX = {'getcontext', 'setcontext', 'DefaultContext', 'BasicContext', 'ExtendedContext'}
_CTXN = ('DefaultContext', 'BasicContext', 'ExtendedContext')
_CTXM = {'clear_flags', 'clear_traps', 'update', 'clear', 'pop', 'popitem', 'setdefault'}
_CTXMSG = '改動了全域設定（decimal 的全域 context）'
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
_ESC = re.compile(r'(?i:x5f)|137|u(?i:005f)|U(?i:0000005f)|(?i:N\{LOW LINE\})')
_ANN = re.compile(r'[()]|__|\blambda\b')
_DISP = {'singledispatch', 'singledispatchmethod'}
_AGS = {'attrgetter': 'attrgetter', 'methodcaller': 'methodcaller'}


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


def _endstr(src, j, q, isf):
    # 找字串結尾；f-string 的 {} 裡允許巢狀字串（含同種引號，Python 3.12 起合法）
    n, k, stk = len(src), j, []
    while k < n:
        c = src[k]
        if c == '\\':
            k += 3 if src.startswith('\r\n', k + 1) else 2
            continue
        if not stk:
            if src.startswith(q, k):
                return k
            if len(q) == 1 and c in '\r\n':
                return -1
            if isf and c == '{':
                if src.startswith('{{', k):
                    k += 2
                    continue
                stk.append([0, False])
            k += 1
            continue
        top = stk[-1]
        if top[1]:
            if src.startswith(q, k):
                return k
            if c == '{':
                stk.append([0, False])
            elif c == '}':
                stk.pop()
            elif len(q) == 1 and c in '\r\n':
                return -1
            k += 1
            continue
        if c in '([{':
            top[0] += 1
        elif c in ')]':
            top[0] -= 1
        elif c == '}':
            if top[0] > 0:
                top[0] -= 1
            else:
                stk.pop()
        elif c == ':' and top[0] <= 0:
            top[1] = True
        elif c in '"\'':
            qq = c * 3 if src.startswith(c * 3, k) else c
            pf = src[max(j, k - 2):k].lower()
            e = _endstr(src, k + len(qq), qq, 'f' in pf or 't' in pf)
            if e < 0:
                return -1
            k = e + len(qq)
            continue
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
            isf = 'f' in pre or 't' in pre
            k = _endstr(src, j, q, isf)
            if k < 0:
                if not lenient:
                    err = '字串沒有結束'
                break
            body = src[j:k]
            i = k + len(q)
            add(('STR', body, pre))
            strs.append((body, pre))
            if isf:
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


def _escus(body):
    # 只有奇數個反斜線開頭的才是真正的跳脫（\\x5f 是字面文字，不是底線）
    k, n = 0, len(body)
    while k < n:
        if body[k] == '\\':
            if _ESC.match(body, k + 1):
                return True
            k += 2
        else:
            k += 1
    return False


def _islit(r):
    if len(r) >= 3 and r[0] == ('OP', '(') and r[-1] == ('OP', ')'):
        r = r[1:-1]
    if not r:
        return None
    out = []
    for x in r:
        if x[0] != 'STR':
            return None
        pre = x[2] if len(x) > 2 else ''
        if ('f' in pre or 't' in pre) and '{' in x[1].replace('{{', ''):
            return None
        out.append(x[1])
    return ''.join(out)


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


def _litbase(t, j, consts):
    if j < 0:
        return None
    x = t[j]
    if x[0] == 'STR':
        e = j
        while j >= 0 and t[j][0] == 'STR':
            j -= 1
        lit = _islit(t[j + 1:e + 1])
        return None if lit is None else [lit]
    if x[0] == 'NAME':
        if x[1] in _KW or (j and t[j - 1] == ('OP', '.')):
            return None
        return consts.get(x[1])
    if x == ('OP', ')'):
        e = j
        j -= 1
        while j >= 0 and t[j][0] == 'STR':
            j -= 1
        if j < 0 or t[j] != ('OP', '(') or j == e - 1:
            return None
        p = t[j - 1] if j else ('OP', '')
        if (p[0] in ('NAME', 'STR', 'NUM') and p[1] not in _KW) or p in (('OP', ')'), ('OP', ']')):
            return None
        lit = _islit(t[j + 1:e])
        return None if lit is None else [lit]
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

    imported, ctxal, ctxfn, aliases = set(), set(), set(), set()
    agmap = dict(_AGS)
    rhsmap, otherb = {}, set()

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
                imported.add(al)
                otherb.add(al)
                if nm in _CTX:
                    ctxfn.add(al)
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

    # 5. for / as 的目標
    loopt = []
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
                loopt.append(seq)
                otherb.update(_tnames(seq))

    # 6. 常數字串、別名、全域 context 追蹤
    consts = {}
    for nm in sorted(rhsmap):
        if nm in otherb:
            continue
        bs = [_islit(r) for r in rhsmap[nm]]
        if all(b is not None for b in bs):
            consts[nm] = bs
    for _r in range(6):
        for nm in sorted(rhsmap):
            rs = rhsmap[nm]
            chs = [_chain(r) for r in rs]
            if nm not in otherb and nm not in aliases and \
                    all(ch and (ch[0] in imported or ch[0] in aliases) for ch in chs):
                aliases.add(nm)
            for r, ch in zip(rs, chs):
                vals = [x[1] for x in r]
                if ch:
                    if ch[-1] in _CTX or ch[-1] in ctxfn:
                        ctxfn.add(nm)
                    if ch[-1] in agmap:
                        agmap[nm] = agmap[ch[-1]]
                    if len(ch) == 1 and ch[0] in ctxal:
                        ctxal.add(nm)
                if len(vals) >= 3 and vals[-2:] == ['(', ')'] and \
                        (vals[-3] in _CTX or vals[-3] in ctxfn):
                    ctxal.add(nm)
                if vals and vals[-1] in _CTXN:
                    ctxal.add(nm)
    impl = imported | aliases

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
    for t in seqs:
        n = len(t)
        for k, x in enumerate(t):
            if x[0] != 'NAME':
                continue
            val = x[1]
            prev = t[k - 1] if k else ('', '')
            nxt = t[k + 1][1] if k + 1 < n and t[k + 1][0] == 'OP' else ''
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
            if val in ('Formatter', 'get_type_hints', 'ForwardRef', 'setcontext'):
                bad('使用了可間接取得屬性或改動全域設定的功能：' + val)
            if val == 'chr' and nxt == '(' and k + 3 < n and t[k + 2][0] == 'NUM' and \
                    t[k + 3] == ('OP', ')') and \
                    t[k + 2][1].lower().replace('_', '') in ('95', '0x5f', '0o137', '0b1011111'):
                bad('用 chr 組出底線，疑似間接組出雙底線名稱')
            agk = agmap.get(val)
            if agk and nxt == '(' and not isdef and (val in _AGS or prev != ('OP', '.')):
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
                parts = [p for p in _split(inner, {','}) if p] or [[]]
                if agk == 'methodcaller':
                    parts = parts[:1]
                for p in parts:
                    lit = _islit(p)
                    if lit is not None:
                        lits = [lit]
                    elif len(p) == 1 and p[0][0] == 'NAME' and p[0][1] in consts:
                        lits = consts[p[0][1]]
                    else:
                        lits = None
                    if lits is None:
                        bad('用非固定字串呼叫 ' + agk + '，可能藉字串間接取得屬性')
                    elif any('__' in b or any(w in b for w in _DANGER) for b in lits):
                        bad('用字串間接取得雙底線或內部屬性（' + agk + '）')
            if prev == ('OP', '.'):
                if val in _DANGER:
                    bad('存取了危險的內部屬性：' + val)
                j = k - 2
                while j >= 2 and t[j][0] == 'NAME' and t[j - 1] == ('OP', '.'):
                    j -= 2
                root = t[j] if j >= 0 else ('', '')
                if root[0] == 'NAME' and root[1] in impl:
                    if val.startswith('_') or val in _DMODS:
                        bad('存取了引入模組的私有或危險屬性：' + root[1] + '.' + val)
                    if val == 'register':
                        bad('修改了引入的類別（register）：' + root[1])
                if val in ('format', 'format_map') and nxt == '(':
                    lits = _litbase(t, k - 2, consts)
                    if lits is None:
                        bad('用非固定字串呼叫 ' + val + '，可能藉字串間接取得屬性')
                    elif any(re.search(dpat, b) for b in lits):
                        bad('用格式字串間接取得雙底線或內部屬性')
                if val in ('clear_flags', 'clear_traps') and \
                        any(y[0] == 'NAME' and (y[1] in _CTX or y[1] in ctxal) for y in t[:k]):
                    bad(_CTXMSG)
                if val in _CTXM and nxt == '(':
                    names = _chainnames(t, k - 2)
                    if names and (names[-1] in ctxal or names[-1] in ctxfn or
                                  any(nm in _CTX for nm in names)):
                        bad(_CTXMSG)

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
            if any(_ANN.search(b) for b in ann):
                bad('型別註記字串會被單一分派執行，疑似藉此執行程式碼')

    for body, pre in strs:
        if 'r' not in pre and _escus(body):
            bad('字串用跳脫字元拼出底線，疑似間接組出雙底線名稱')
    return v
```

```python
"""扎岡的精煉器：不用 AI，只做保證安全的刪減，一次一步，直到沒有可刪的地方。"""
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
import re
import statistics
import string
import typing

# ---------------- tables ----------------

_MODS = {m.__name__: m for m in (
    bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq,
    itertools, math, operator, re, statistics, string, typing)}

_STD = frozenset((
    'abc argparse array asyncio base64 binascii bz2 calendar cmath codecs '
    'colorsys configparser contextlib contextvars copy csv datetime difflib '
    'email fnmatch gc getpass glob graphlib gzip hashlib hmac html http io '
    'ipaddress json keyword locale logging lzma mimetypes numbers os pathlib '
    'pickle platform pprint queue random reprlib secrets shlex shutil struct '
    'subprocess sys tempfile textwrap threading time timeit traceback types '
    'unicodedata urllib uuid warnings weakref xml zipfile zlib concurrent').split())
_DOTTED = frozenset(('os.path', 'collections.abc', 'urllib.parse', 'urllib.request',
                     'xml.etree.ElementTree', 'concurrent.futures', 'email.message',
                     'http.client', 'logging.handlers'))
_FROM = {k: frozenset(v.split()) for k, v in {
    'os': 'path getcwd listdir environ sep linesep name',
    'sys': 'argv exit path stdout stderr stdin maxsize version platform',
    'json': 'dumps loads dump load JSONDecodeError',
    'random': 'randint choice choices random shuffle seed sample uniform randrange',
    'datetime': 'datetime date time timedelta timezone',
    'copy': 'copy deepcopy',
    'pprint': 'pprint pformat',
    'time': 'time sleep perf_counter monotonic',
    'pathlib': 'Path PurePath',
    'abc': 'ABC ABCMeta abstractmethod',
    'contextlib': 'contextmanager suppress',
    'os.path': 'join exists basename dirname abspath splitext isfile isdir',
    'types': 'SimpleNamespace',
}.items()}
_IMPORT_RISK = frozenset(('globals', 'locals', 'vars', 'eval', 'exec', 'getattr',
                          'importlib', 'modules', 'dir'))

_KW = frozenset((
    'False None True and as assert async await break class continue def del '
    'elif else except finally for from global if import in is lambda nonlocal '
    'not or pass raise return try while with yield').split())

# longest operators first, so the tokenizer can take the first match
_OPS = tuple((
    '**= //= >>= <<= ... ** // >> << <= >= == != -> += -= *= /= %= &= |= ^= @= := '
    '+ - * / % @ & | ^ ~ < > ( ) [ ] { } , : . ; =').split())
_OPEN = frozenset('([{')
_CLOSE = frozenset(')]}')
_AUG = frozenset(o + '=' for o in '+ - * / // % ** >> << & | ^ @'.split())
_PREFIXES = frozenset(('r', 'u', 'f', 'b', 'br', 'rb', 'fr', 'rf'))
_DUNDER = '_' * 2
_DIMP = _DUNDER + 'import' + _DUNDER
_CLAUSES = frozenset(('elif', 'else', 'except', 'finally'))
_TERMS = frozenset(('return', 'raise', 'continue', 'break'))
_INTROSPECT = frozenset(('locals', 'vars', 'eval', 'exec', 'dir', 'globals',
                         'nonlocal', 'global', 'del'))
_SAFE_BUILTINS = frozenset((
    'abs all any ascii bin bool bytearray bytes callable chr dict divmod enumerate '
    'filter float format frozenset hash hex id int isinstance issubclass iter len '
    'list map max min next object oct ord pow print range repr reversed round set '
    'slice sorted str sum tuple type zip Exception ValueError TypeError KeyError '
    'IndexError RuntimeError ZeroDivisionError AttributeError StopIteration '
    'NotImplementedError ArithmeticError LookupError AssertionError OverflowError').split())
_CMPOPS = frozenset(('<', '>', '<=', '>=', '==', '!='))
_REALOPS = frozenset(('+', '-', '*', '/', '//', '%', '**', '@', '|', '&', '^', '<<', '>>')) | _CMPOPS
_FOLDOPS = frozenset(('+', '-', '*', '/', '//', '%', '**'))
_BPREC = {'|': -3, '^': -2, '&': -1, '<<': 0, '>>': 0, '+': 1, '-': 1,
          '*': 2, '/': 2, '//': 2, '%': 2, '@': 2, '**': 4}
_ARITH_PREV = frozenset((
    '(', '[', '{', ',', '=', ':', ';', ':=', '->', 'return', 'if', 'elif',
    'while', 'and', 'or', 'not', 'in', 'else', 'yield', 'assert')) | _AUG | _CMPOPS
_ARITH_NEXT = frozenset((
    ')', ']', '}', ',', ':', ';', 'if', 'else', 'and', 'or', 'for', 'in',
    'not')) | _CMPOPS
_LIM = 2 ** 64
_BIN = {'+': operator.add, '-': operator.sub, '*': operator.mul, '/': operator.truediv,
        '//': operator.floordiv, '%': operator.mod, '**': operator.pow,
        '<<': operator.lshift, '>>': operator.rshift, '&': operator.and_,
        '|': operator.or_, '^': operator.xor}
_CMPF = {'==': operator.eq, '!=': operator.ne, '<': operator.lt, '>': operator.gt,
         '<=': operator.le, '>=': operator.ge}
_LEVELS = (('|',), ('^',), ('&',), ('<<', '>>'), ('+', '-'), ('*', '/', '//', '%'))

Tok = collections.namedtuple('Tok', 'kind text start end')
LL = collections.namedtuple('LL', 'toks indent start end')        # one logical line
Prog = collections.namedtuple('Prog', 'src lls isl bend scope')   # bend: block end, scope: enclosing def/class

_NAME_RE = re.compile(r'[^\W\d]\w*')
_NUM_RE = re.compile(
    r'0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|'
    r'(?:[0-9][0-9_]*(?:\.[0-9_]*)?|\.[0-9][0-9_]*)(?:[eE][+-]?[0-9][0-9_]*)?[jJ]?')
_DEC_RE = re.compile(r'[0-9][0-9_]*')
_FLT_RE = re.compile(r'[0-9_]*\.?[0-9_]*(?:[eE][+-]?[0-9_]+)?')


class _Bad(Exception):
    pass


# ---------------- token helpers ----------------

def _op(x, *texts):
    return x is not None and x.kind == 'OP' and x.text in texts


def _nm(x, *texts):
    return x is not None and x.kind == 'NAME' and x.text in texts


def _str_prefix(s):
    return re.match('[^\'"]*', s).group()


def _fstr(x):
    return x.kind == 'STRING' and 'f' in _str_prefix(x.text).lower()


def _fstr_words(toks):
    return collections.Counter(w for x in toks if _fstr(x) for w in _NAME_RE.findall(x.text))


def _walk(toks):
    """Yield (index, token, bracket depth) for every token that is not a bracket."""
    depth = 0
    for i, x in enumerate(toks):
        if _op(x, *_OPEN):
            depth += 1
        elif _op(x, *_CLOSE):
            depth -= 1
        else:
            yield i, x, depth


def _match(t, i):
    depth = 0
    for j in range(i, len(t)):
        if _op(t[j], *_OPEN):
            depth += 1
        elif _op(t[j], *_CLOSE):
            depth -= 1
            if depth == 0:
                return j
    return None


def _split_top(toks):
    parts, depth = [[]], 0
    for x in toks:
        if _op(x, *_OPEN):
            depth += 1
        elif _op(x, *_CLOSE):
            depth -= 1
        elif depth == 0 and _op(x, ','):
            parts.append([])
            continue
        parts[-1].append(x)
    return parts


def _cond_split(t):
    """Index of the top-level ':' that ends a header, searching from token 1."""
    return next((i + 1 for i, x, d in _walk(t[1:]) if d == 0 and _op(x, ':')), None)


def _assign_name(t):
    """The name in a plain `name = expr` line, else None."""
    if len(t) >= 3 and t[0].kind == 'NAME' and t[0].text not in _KW and _op(t[1], '='):
        return t[0].text
    return None


# ---------------- tokenizer and line structure ----------------

def _scan_string(src, start, qpos, toks, isl):
    n, ch = len(src), src[qpos]
    q = ch * 3 if src.startswith(ch * 3, qpos) else ch
    i = qpos + len(q)
    while not src.startswith(q, i):
        if i >= n:
            raise _Bad()
        if src[i] == '\\':
            if src.startswith('\r\n', i + 1):
                isl.add(i + 3)
                i += 3
                continue
            if src.startswith('\n', i + 1):
                isl.add(i + 2)
            i += 2
            continue
        if src[i] == '\n':
            if len(q) == 1:
                raise _Bad()
            isl.add(i + 1)
        i += 1
    i += len(q)
    toks.append(Tok('STRING', src[start:i], start, i))
    return i


def _tokenize(src):
    """Tokens plus `isl`: positions that start a line inside a string literal."""
    toks, isl = [], set()
    n, i, depth, pending = len(src), 0, 0, False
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
            elif src.startswith('\\\r\n', i):
                i += 3
            else:
                raise _Bad()
            continue
        pending = True
        if c in '\'"':
            i = _scan_string(src, i, i, toks, isl)
            continue
        m = _NAME_RE.match(src, i)
        if m:
            j, word = m.end(), m.group()
            if j < n and src[j] in '\'"' and word.lower() in _PREFIXES:
                i = _scan_string(src, i, j, toks, isl)
            else:
                toks.append(Tok('NAME', word, i, j))
                i = j
            continue
        if c.isdigit() or (c == '.' and i + 1 < n and src[i + 1].isdigit()):
            m = _NUM_RE.match(src, i)
            if not m:
                raise _Bad()
            toks.append(Tok('NUMBER', m.group(), i, m.end()))
            i = m.end()
            continue
        op = next((o for o in _OPS if src.startswith(o, i)), None)
        if op is None:
            raise _Bad()
        depth += (op in _OPEN) - (op in _CLOSE)
        if depth < 0:
            raise _Bad()
        toks.append(Tok('OP', op, i, i + len(op)))
        i += len(op)
    if depth:
        raise _Bad()
    if pending:
        toks.append(Tok('NEWLINE', '', n, n))
    return toks, isl


def _head_word(ll):
    t = ll.toks
    return t[1].text if t[0].text == 'async' and len(t) > 1 else t[0].text


def _is_header(ll):
    return len(ll.toks) > 1 and _op(ll.toks[-1], ':')


def _is_def(ll):
    return _is_header(ll) and _head_word(ll) == 'def'


def _def_name(ll):
    t = ll.toks
    i = 1 if t[0].text == 'def' else 2
    return t[i].text if i < len(t) and t[i].kind == 'NAME' else None


def _parse(src):
    toks, isl = _tokenize(src)
    lls, cur = [], []
    for tk in toks:
        if tk.kind != 'NEWLINE':
            cur.append(tk)
            continue
        if not cur:
            continue
        ls = src.rfind('\n', 0, cur[0].start) + 1
        ind = src[ls:cur[0].start]
        if ind.strip(' '):
            raise _Bad()
        lls.append(LL(tuple(cur), len(ind), ls, tk.end if tk.text else len(src)))
        cur = []
    total = len(lls)
    bend, scope, stack = [], [], []
    for k in range(total):
        j = k + 1
        while j < total and lls[j].indent > lls[k].indent:
            j += 1
        bend.append(j)
        while stack and lls[stack[-1]].indent >= lls[k].indent:
            stack.pop()
        scope.append(stack[-1] if stack else -1)
        if _is_header(lls[k]) and _head_word(lls[k]) in ('def', 'class'):
            stack.append(k)
    return Prog(src, lls, isl, bend, scope)


def _in_def(P, f):
    return f >= 0 and _is_def(P.lls[f])


def _params(ll):
    t = ll.toks
    i = 0
    while i < len(t) and t[i].text != '(':
        i += 1
    names, depth, expect, lam = set(), 0, True, False
    for x in t[i:]:
        if _op(x, *_OPEN):
            depth += 1
            if depth == 1:
                continue
        elif _op(x, *_CLOSE):
            depth -= 1
            if depth == 0:
                break
        if depth != 1:
            continue
        if lam:
            lam = not _op(x, ':')
        elif _nm(x, 'lambda'):
            lam, expect = True, False
        elif _op(x, ','):
            expect = True
        elif expect and not _op(x, '*', '**'):
            if x.kind == 'NAME':
                names.add(x.text)
            expect = False
    return names


def _siblings(P, k):
    lls, ind = P.lls, P.lls[k].indent
    j = k - 1
    while j >= 0 and lls[j].indent >= ind:
        j -= 1
    hi = P.bend[j] if j >= 0 else len(lls)
    return [m for m in range(j + 1, hi) if lls[m].indent == ind]


def _has_sibling(P, k):
    return any(m != k for m in _siblings(P, k))


# ---------------- edits ----------------

def _drop(P, a, b):
    """Edit that deletes lines a..b-1, leaving `pass` if the block would become empty."""
    other = any(m < a or m >= b for m in _siblings(P, a))
    return (P.lls[a].start, P.lls[b - 1].end, '' if other else ' ' * P.lls[a].indent + 'pass\n')


def _dedent(P, a, b, delta, edits):
    """Queue edits removing `delta` leading spaces from lines a..b-1."""
    if delta <= 0:
        return False
    src, pos, e = P.src, P.lls[a].start, P.lls[b - 1].end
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
    if any(a[1] > b[0] for a, b in zip(edits, edits[1:])):
        raise _Bad()
    for s, e, t in reversed(edits):
        src = src[:s] + t + src[e:]
    return src


# ---------------- name binding checks ----------------

def _precise_bound(ll):
    """Every name this line might bind."""
    t, names = ll.toks, set()
    for idx, x, depth in _walk(t):
        w = x.text
        if x.kind == 'OP':
            if w == ':=':
                if idx > 0 and t[idx - 1].kind == 'NAME':
                    names.add(t[idx - 1].text)
            elif depth == 0 and (w == '=' or w in _AUG):
                names.update(z.text for z in t[:idx] if z.kind == 'NAME')
            continue
        if x.kind != 'NAME':
            continue
        if w in ('as', 'def', 'class'):
            if idx + 1 < len(t) and t[idx + 1].kind == 'NAME':
                names.add(t[idx + 1].text)
        elif w in ('import', 'global', 'nonlocal', 'del'):
            names.update(z.text for z in t[idx + 1:] if z.kind == 'NAME')
        elif w in ('for', 'lambda'):
            d2 = 0
            for z in t[idx + 1:]:
                if _op(z, *_OPEN):
                    d2 += 1
                elif _op(z, *_CLOSE):
                    d2 -= 1
                    if d2 < 0:
                        break
                elif d2 == 0 and (_nm(z, 'in') if w == 'for' else _op(z, ':')):
                    break
                if z.kind == 'NAME':
                    names.add(z.text)
        elif w in ('match', 'case') and idx == 0:
            names.update(z.text for z in t if z.kind == 'NAME')
    return names


def _strict_local(P, f, name, segset, params):
    if name in params:
        return True
    for m in range(f + 1, P.bend[f]):
        if m in segset or P.scope[m] != f:
            continue
        t = P.lls[m].toks
        if len(t) >= 2 and _nm(t[0], name) and _op(t[1], '=', *_AUG):
            return True
        if len(t) >= 3 and t[0].text == 'for' and _nm(t[1], name) and t[2].text == 'in':
            return True
    return False


def _seg_ok(P, f, seg):
    """Can lines `seg` of function f be removed without changing what other lines see?"""
    if not _in_def(P, f):
        return False
    segset = set(seg)
    lines = [P.lls[m] for m in seg]
    if any(_nm(x, 'yield', 'await', 'global', 'nonlocal') for ll in lines for x in ll.toks):
        return False
    cands = set().union(*(_precise_bound(ll) for ll in lines)) - _KW
    if not cands:
        return True
    outside = collections.Counter()
    for m in range(f, P.bend[f]):
        if m not in segset:
            outside.update(x.text for x in P.lls[m].toks if x.kind == 'NAME')
            outside.update(_fstr_words(P.lls[m].toks))
    params = _params(P.lls[f])
    return all(not outside[nm] or _strict_local(P, f, nm, segset, params) for nm in cands)


# ---------------- unused imports ----------------

def _import_ok(mod, core, wide):
    """Is removing this import guaranteed side-effect free?"""
    if mod is None:
        parts = [p for p in core if p != '.']
        if not parts or any(_DUNDER in p for p in parts):
            return False
        if len(parts) == 1:
            return parts[0] in _MODS or (wide and parts[0] in _STD)
        if parts == ['collections', 'abc']:
            return hasattr(collections, 'abc')
        return wide and '.'.join(parts) in _DOTTED
    if len(core) != 1 or _DUNDER in core[0]:
        return False
    name = core[0]
    if mod in _MODS:
        return hasattr(_MODS[mod], name)
    if mod == 'collections.abc' and hasattr(collections, 'abc'):
        return hasattr(collections.abc, name)
    return wide and name in _FROM.get(mod, ())


def _import_edit(P, k, cnt, wide):
    t = P.lls[k].toks
    if not _nm(t[0], 'import', 'from'):
        return None
    if not all(x.kind == 'NAME' or _op(x, '(', ')', ',', '.') for x in t):
        return None
    paren = any(_op(x, '(', ')') for x in t)
    texts = [x.text for x in t if not _op(x, '(', ')')]
    own = collections.Counter(texts)
    if texts[0] == 'import':
        if paren:
            return None
        mod, body, prefix = None, texts[1:], 'import '
    else:
        if 'import' not in texts:
            return None
        ii = texts.index('import')
        mod = ''.join(texts[1:ii])
        if not mod or texts[1] == '.' or _DUNDER in mod:
            return None
        body, prefix = texts[ii + 1:], 'from ' + mod + ' import '
    items = [[]]
    for s in body:
        if s == ',':
            items.append([])
        else:
            items[-1].append(s)
    if paren and len(items) > 1 and not items[-1]:
        items.pop()
    if not all(items):
        return None
    keep, removed = [], False
    for it in items:
        ai = it.index('as') if 'as' in it else None
        if ai is not None and len(it) != ai + 2:
            return None
        core = it if ai is None else it[:ai]
        if not core:
            return None
        bound = it[0] if ai is None else it[ai + 1]
        if cnt[bound] - own[bound] <= 0 and _import_ok(mod, core, wide):
            removed = True
        else:
            keep.append(''.join(' as ' if s == 'as' else s for s in it))
    if not removed:
        return None
    if keep:
        return (t[0].start, t[-1].end, prefix + ', '.join(keep))
    return _drop(P, k, k + 1)


def _t_imports(P):
    cnt, wide = collections.Counter(), True
    for ll in P.lls:
        names = [x.text for x in ll.toks if x.kind == 'NAME']
        cnt.update(names)
        cnt.update(_fstr_words(ll.toks))
        wide = wide and not any(w in _IMPORT_RISK or w == _DIMP for w in names)
    for k in range(len(P.lls)):
        edit = _import_edit(P, k, cnt, wide)
        if edit:
            return [edit]
    return None


# ---------------- unreachable code ----------------

def _clause_end(P, m, d):
    """End of clause m if every path through it leaves the block, else None."""
    lls, ll = P.lls, P.lls[m]
    ct = ll.toks
    if any(_op(x, ';') for x in ct):
        return None
    if _is_header(ll):
        b = P.bend[m]
        if b == m + 1:
            return None
        bind = lls[m + 1].indent
        last = None
        for s in range(m + 1, b):
            if lls[s].indent == bind and lls[s].toks[0].text not in _CLAUSES:
                last = s
        if last is None or _term_end(P, last, d + 1) is None:
            return None
        return b
    ci = _cond_split(ct)
    if ci is not None and ci + 1 < len(ct) and _nm(ct[ci + 1], *_TERMS):
        return m + 1
    return None


def _term_end(P, k, d):
    """If statement k always returns/raises/continues/breaks, the line after it."""
    if d > 40:
        return None
    lls = P.lls
    t = lls[k].toks
    if t[0].kind != 'NAME':
        return None
    if t[0].text in _TERMS:
        return None if any(_op(x, ';') for x in t) else k + 1
    if t[0].text != 'if':
        return None
    ind, m = lls[k].indent, k
    while True:
        e = _clause_end(P, m, d)
        if e is None:
            return None
        if lls[m].toks[0].text == 'else':
            return e
        if e >= len(lls) or lls[e].indent != ind or lls[e].toks[0].text not in ('elif', 'else'):
            return None
        m = e


def _t_unreach(P):
    lls, total = P.lls, len(P.lls)
    for k, ll in enumerate(lls):
        if ll.indent == 0 or ll.toks[0].text in _CLAUSES:
            continue
        e = _term_end(P, k, 0)
        if e is None or e >= total or lls[e].indent != ll.indent or lls[e].toks[0].text in _CLAUSES:
            continue
        j = e
        while j < total and lls[j].indent >= ll.indent:
            j += 1
        if _seg_ok(P, P.scope[k], list(range(e, j))):
            return [(lls[e].start, lls[j - 1].end, '')]
    return None


# ---------------- literals ----------------

def _num(s):
    if _DEC_RE.fullmatch(s):
        try:
            return int(s.replace('_', ''))
        except ValueError:
            return None
    if _FLT_RE.fullmatch(s) and any(c.isdigit() for c in s) and any(c in s for c in '.eE'):
        try:
            v = float(s.replace('_', ''))
        except ValueError:
            return None
        if math.isfinite(v):
            return v
    return None


def _truth(tok):
    if tok.kind == 'NAME':
        return {'True': True, 'False': False, 'None': False}.get(tok.text)
    if tok.kind == 'NUMBER':
        v = _num(tok.text)
        return None if v is None else v != 0
    return None


def _lit(tok):
    if tok.kind == 'NUMBER':
        return _num(tok.text)
    s = tok.text
    if (tok.kind == 'STRING' and len(s) >= 2 and s[0] in '\'"' and s[-1] == s[0]
            and '\\' not in s and '\n' not in s and not s.startswith(s[0] * 3)
            and s[0] not in s[1:-1]):
        return s[1:-1]
    return None


def _fmt(v):
    if v is None or isinstance(v, (bool, int)):
        return str(v)
    return repr(v)


# ---------------- constant expression evaluator ----------------

def _chk(v):
    """Accept only small, finite, plain values."""
    if v is None or isinstance(v, bool):
        return v
    if isinstance(v, int):
        ok = abs(v) < _LIM
    elif isinstance(v, float):
        ok = math.isfinite(v)
    elif isinstance(v, str):
        ok = len(v) <= 200
    else:
        ok = False
    if not ok:
        raise _Bad()
    return v


def _binop(x, o, y):
    if x is None or y is None:
        raise _Bad()
    xs, ys = isinstance(x, str), isinstance(y, str)
    if xs or ys:
        c = x if ys else y
        ok = (o == '+' and xs and ys) or (o == '*' and xs != ys and not isinstance(c, float)
                                          and c <= 1000)
    elif o == '**' and isinstance(x, int) and isinstance(y, int):
        ok = y <= 64 and abs(x).bit_length() * max(y, 0) <= 64
    elif o in ('<<', '>>', '&', '|', '^'):
        ok = (not isinstance(x, float) and not isinstance(y, float)
              and (o not in ('<<', '>>') or 0 <= y <= 64))
    else:
        ok = True
    if not ok:
        raise _Bad()
    try:
        r = _BIN[o](x, y)
    except (ArithmeticError, ValueError, TypeError):
        raise _Bad()
    return _chk(r)


def _unary(o, v):
    if v is None or isinstance(v, str) or (o == '~' and isinstance(v, (float, bool))):
        raise _Bad()
    return _chk({'-': operator.neg, '+': operator.pos, '~': operator.invert}[o](v))


def _cmpv(x, o, y):
    if o not in ('==', '!=') and (x is None or y is None or isinstance(x, str) != isinstance(y, str)):
        raise _Bad()
    try:
        return _CMPF[o](x, y)
    except TypeError:
        raise _Bad()


class _CE(object):
    """Recursive-descent evaluator for constant expressions; raises _Bad on anything else."""

    def __init__(self, toks):
        self.t, self.i, self.d = toks, 0, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def at(self, text):
        x = self.peek()
        return x is not None and x.kind in ('OP', 'NAME') and x.text == text

    def op_in(self, ops):
        x = self.peek()
        if _op(x, *ops):
            self.i += 1
            return x.text
        return None

    def full(self):
        v = self.or_()
        if self.i != len(self.t):
            raise _Bad()
        return _chk(v)

    def or_(self):
        self.d += 1
        if self.d > 60:
            raise _Bad()
        v = self.and_()
        while self.at('or'):
            self.i += 1
            w = self.and_()
            v = v or w
        self.d -= 1
        return v

    def and_(self):
        v = self.not_()
        while self.at('and'):
            self.i += 1
            w = self.not_()
            v = v and w
        return v

    def not_(self):
        if self.at('not'):
            self.i += 1
            return not self.not_()
        return self.cmp()

    def cmp(self):
        items, ops = [self.binary()], []
        while True:
            o = self.op_in(_CMPOPS)
            if o is None:
                break
            ops.append(o)
            items.append(self.binary())
        if not ops:
            return items[0]
        return all(_cmpv(items[j], o, items[j + 1]) for j, o in enumerate(ops))

    def binary(self, lvl=0):
        """Left-associative binary operators, one precedence level per _LEVELS entry."""
        last = lvl == len(_LEVELS) - 1
        v = self.factor() if last else self.binary(lvl + 1)
        while True:
            o = self.op_in(_LEVELS[lvl])
            if o is None:
                return v
            v = _binop(v, o, self.factor() if last else self.binary(lvl + 1))

    def factor(self):
        o = self.op_in(('-', '+', '~'))
        if o is None:
            return self.power()
        self.d += 1
        if self.d > 60:
            raise _Bad()
        v = _unary(o, self.factor())
        self.d -= 1
        return v

    def power(self):
        v = self.atom()
        return _binop(v, '**', self.factor()) if self.op_in(('**',)) else v

    def atom(self):
        x = self.peek()
        if x is None:
            raise _Bad()
        self.i += 1
        if x.kind == 'NUMBER':
            v = _num(x.text)
            if v is None:
                raise _Bad()
            return v
        if x.kind == 'STRING':
            parts = [x]
            while self.peek() is not None and self.peek().kind == 'STRING':
                parts.append(self.peek())
                self.i += 1
            vals = [_lit(p) for p in parts]
            if None in vals:
                raise _Bad()
            return _chk(''.join(vals))
        if _nm(x, 'True', 'False', 'None'):
            return {'True': True, 'False': False, 'None': None}[x.text]
        if _op(x, '('):
            v = self.or_()
            if not self.at(')'):
                raise _Bad()
            self.i += 1
            return v
        raise _Bad()


def _ceval(toks):
    """(True, value) if toks are a safe constant expression, else (False, None)."""
    if not toks:
        return False, None
    try:
        return True, _CE(list(toks)).full()
    except Exception:
        return False, None


def _fold_worth(toks):
    """Folding only pays off with two or more literals, or a `not`."""
    n, prev_str = 0, False
    for x in toks:
        if x.kind == 'STRING':
            n += not prev_str
            prev_str = True
            continue
        prev_str = False
        if x.kind == 'NUMBER' or _nm(x, 'True', 'False', 'None'):
            n += 1
        elif _nm(x, 'not'):
            return True
    return n >= 2


# ---------------- constant conditions ----------------

def _cond_val(toks):
    if not toks:
        return None
    if len(toks) == 1 and _truth(toks[0]) is not None:
        return _truth(toks[0])
    ok, v = _ceval(toks)
    return bool(v) if ok else None


def _chain(P, bk, ind):
    """The elif/else clauses following an if/elif block: (line, end, has_block)."""
    lls, chain, m = P.lls, [], bk
    while m < len(lls) and lls[m].indent == ind and lls[m].toks[0].text in ('elif', 'else'):
        cb = _is_header(lls[m])
        ce = P.bend[m] if cb else m + 1
        chain.append((m, ce, cb))
        if lls[m].toks[0].text == 'else':
            break
        m = ce
    return chain


def _const_edits(P, k, f, ci, val, block, bk, chain):
    lls, ll = P.lls, P.lls[k]
    t, ind, kw = ll.toks, ll.indent, ll.toks[0].text
    if kw == 'while' and (val or chain):
        return None
    if val:
        # condition always true: keep this body, drop the rest of the chain
        removed = [x for a, b, _ in chain for x in range(a, b)]
        if removed and not _seg_ok(P, f, removed):
            return None
        edits = [(lls[chain[0][0]].start, lls[chain[-1][1] - 1].end, '')] if chain else []
        if kw == 'elif':
            return edits + [(t[0].start, t[ci].end, 'else:')]
        if not block:
            return edits + [(t[0].start, t[ci + 1].start, '')]
        edits.append((ll.start, lls[k + 1].start, ''))
        return edits if _dedent(P, k + 1, bk, lls[k + 1].indent - ind, edits) else None
    # condition always false: drop this clause
    if not _seg_ok(P, f, list(range(k, bk))):
        return None
    if kw == 'elif':
        return [(ll.start, lls[bk - 1].end, '')]
    if not chain:
        return [_drop(P, k, bk)]
    m, ce, cb = chain[0]
    ct = lls[m].toks
    edits = [(ll.start, lls[m].start, '')]
    if ct[0].text == 'elif':
        return edits + [(ct[0].start, ct[0].end, 'if')]
    if cb:
        if ce == m + 1:
            return None
        edits.append((lls[m].start, lls[m + 1].start, ''))
        return edits if _dedent(P, m + 1, ce, lls[m + 1].indent - ind, edits) else None
    if len(ct) < 3 or ct[1].text != ':':
        return None
    return edits + [(ct[0].start, ct[2].start, '')]


def _t_const(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) < 3 or not _nm(t[0], 'if', 'while', 'elif') or ll.indent == 0:
            continue
        ci = _cond_split(t)
        if ci is None or ci < 2:
            continue
        val = _cond_val(t[1:ci])
        f = P.scope[k]
        if val is None or not _in_def(P, f):
            continue
        block = ci == len(t) - 1
        bk = P.bend[k] if block else k + 1
        if block and bk == k + 1:
            continue
        edits = _const_edits(P, k, f, ci, val, block, bk, _chain(P, bk, ll.indent))
        if edits:
            return edits
    return None


# ---------------- temp inlining ----------------

def _rhs_ok(rest):
    for _, x, depth in _walk(rest):
        if (_op(x, ';', ':=') or (depth == 0 and _op(x, '=', *_AUG))
                or _nm(x, 'yield', 'await')):
            return False
    return True


def _region(s, ll):
    """(lo, hi, kind): the token span of line s where an inlined value may go."""
    h = s[0]
    if h.kind != 'NAME':
        return None
    w, n = h.text, len(s)
    if w == 'return':
        return (1, n, 'ret')
    if w == 'raise':
        return (1, n, 'other')
    if w == 'if':
        return (1, n - 1, 'other') if _is_header(ll) else None
    if w == 'for':
        if not _is_header(ll):
            return None
        for i, x, d in _walk(s):
            if d == 0 and _nm(x, 'in'):
                return (i + 1, n - 1, 'other')
        return None
    if w in _KW:
        return None
    marks = [i for i, x, d in _walk(s) if d == 0 and _op(x, '=', ':', ':=', *_AUG)]
    if not marks:
        return (0, n, 'other')
    if marks == [1] and s[1].text == '=' and n > 2:
        return (2, n, 'asg')
    return None


def _defs_info(P):
    """Names whose calls are known safe, and module aliases that are never rebound."""
    bind, allparams = collections.Counter(), set()
    for ll in P.lls:
        bind.update(_precise_bound(ll))
        if _is_def(ll):
            allparams |= _params(ll)

    def free(nm, count):
        return bind[nm] == count and nm not in allparams

    mods = {}
    for ll in P.lls:
        tx = [x.text for x in ll.toks]
        if ll.indent != 0 or tx[0] != 'import' or len(tx) < 2 or tx[1] not in _MODS:
            continue
        if len(tx) == 2:
            nm = tx[1]
        elif len(tx) == 4 and tx[2] == 'as':
            nm = tx[3]
        else:
            continue
        if free(nm, 1):
            mods[nm] = _MODS[tx[1]]
    calls = {nm for nm in _SAFE_BUILTINS if free(nm, 0)}
    defcount = collections.Counter(_def_name(ll) for ll in P.lls if ll.indent == 0 and _is_def(ll))
    calls |= {nm for nm, c in defcount.items() if nm and c == 1 and free(nm, 1)}
    return calls, mods


def _sure_locals(P, f, k):
    """Names assigned on earlier lines of the same block as line k."""
    lls, ind, out = P.lls, P.lls[k].indent, set()
    for j in range(k - 1, f, -1):
        if lls[j].indent < ind:
            break
        if lls[j].indent == ind and _assign_name(lls[j].toks):
            out.add(lls[j].toks[0].text)
    return out


def _atom_ok(x, loads):
    if x.kind == 'NUMBER':
        return True
    if x.kind == 'STRING':
        return not _fstr(x)
    if x.kind == 'NAME':
        return x.text in ('True', 'False', 'None') or (x.text in loads and x.text not in _KW)
    return False


def _prefix_ok(pre, loads, calls, mods):
    """Does evaluating `pre` before the temp keep the original evaluation order safe?"""
    i, n, depth = 0, len(pre), 0
    pending, prev_unary = set(), False
    while i < n:
        x = pre[i]
        nx = pre[i + 1] if i + 1 < n else None
        if _op(x, *_OPEN):
            depth += 1
            i += 1
            prev_unary = False
            continue
        if _op(x, '-', '+', '~') or _nm(x, 'not'):
            i += 1
            prev_unary = True
            continue
        step = 0
        if nx is not None and x.kind == 'NAME' and x.text not in _KW and nx.kind == 'OP':
            if nx.text == '(' and x.text in calls:
                step, depth = 2, depth + 1
            elif nx.text == '[' and x.text in loads:
                step, depth = 2, depth + 1
            elif nx.text == '=' and i > 0 and _op(pre[i - 1], '(', ','):
                step = 2
            elif (nx.text == '.' and x.text in mods and i + 3 < n
                  and pre[i + 2].kind == 'NAME' and _op(pre[i + 3], '(')
                  and _DUNDER not in pre[i + 2].text
                  and hasattr(mods[x.text], pre[i + 2].text)):
                step, depth = 4, depth + 1
        if step:
            i += step
            prev_unary = False
            continue
        if nx is not None and _op(nx, ',', *_REALOPS) and _atom_ok(x, loads):
            if prev_unary or depth in pending:
                return False
            if nx.text in _REALOPS:
                pending.add(depth)
            i += 2
            prev_unary = False
            continue
        return False
    return True


def _t_temp(P):
    lls = P.lls
    info = None
    for k in range(len(lls) - 1):
        ll, n2 = lls[k], lls[k + 1]
        t, s = ll.toks, n2.toks
        y = _assign_name(t)
        if y is None:
            continue
        rest = t[2:]
        f = P.scope[k]
        if (not _rhs_ok(rest) or n2.indent != ll.indent or not _in_def(P, f)
                or P.scope[k + 1] != f or any(_op(x, ';') for x in s)):
            continue
        ypos = [i for i, x in enumerate(s) if _nm(x, y)]
        if len(ypos) != 1:
            continue
        yi = ypos[0]
        body = range(f, P.bend[f])
        if any(x.kind == 'NAME' and x.text in _INTROSPECT for m in body for x in lls[m].toks):
            continue
        if any(_fstr_words(lls[m].toks)[y] for m in body):
            continue
        rhs_cnt = sum(1 for x in rest if _nm(x, y))
        if sum(1 for m in body[1:] for x in lls[m].toks if _nm(x, y)) != 2 + rhs_cnt:
            continue
        params = _params(lls[f])
        reg = _region(s, n2)
        if reg is None:
            continue
        lo, hi, kind = reg
        if not lo <= yi < hi:
            continue
        whole = yi == lo and hi == lo + 1
        if rhs_cnt and (y not in params or kind != 'ret' or not whole
                        or any(_nm(x, 'lambda', 'for') for x in rest)):
            continue
        if yi + 1 < len(s) and _op(s[yi + 1], '=', ':='):
            continue
        pre = s[lo:yi]
        if pre:
            if info is None:
                info = _defs_info(P)
            calls, mods = info
            loads = params | _sure_locals(P, f, k)
            if not _prefix_ok(pre, loads, calls | loads, mods):
                continue
        if any(_nm(x, 'if', 'for', 'async', 'yield', 'await') and d <= 0
               for _, x, d in _walk(s[yi + 1:hi])):
            continue
        etext = P.src[rest[0].start:rest[-1].end]
        nxt_dot = yi + 1 < len(s) and _op(s[yi + 1], '.')
        bare = (whole and kind in ('ret', 'asg')) or (len(rest) == 1 and (
            rest[0].kind in ('NAME', 'STRING') or (rest[0].kind == 'NUMBER' and not nxt_dot)))
        new = etext if bare else '(' + etext + ')'
        return [(ll.start, ll.end, ''), (s[yi].start, s[yi].end, new)]
    return None


# ---------------- small removals ----------------

def _t_pass(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        tx = [x.text for x in ll.toks]
        if (tx == ['pass'] and _has_sibling(P, k)) or tx == ['else', ':', 'pass']:
            return [(ll.start, ll.end, '')]
        if (tx == ['else', ':'] and P.bend[k] == k + 2
                and [x.text for x in lls[k + 1].toks] == ['pass']):
            return [(ll.start, lls[k + 1].end, '')]
    return None


def _t_retnone(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) == 2 and _nm(t[0], 'return') and _nm(t[1], 'None') and _in_def(P, P.scope[k]):
            return [(t[0].end, t[1].end, '')]
    for k, ll in enumerate(lls):
        t = ll.toks
        f = P.scope[k]
        if (len(t) == 1 and _nm(t[0], 'return') and _in_def(P, f) and P.bend[f] == k + 1
                and f + 1 < len(lls) and lls[f + 1].indent == ll.indent and _has_sibling(P, k)):
            return [(ll.start, ll.end, '')]
    return None


def _lit_stmt(t):
    if all(x.kind == 'STRING' for x in t):
        return not any(_fstr(x) for x in t)
    return len(t) == 1 and (t[0].kind == 'NUMBER' or _nm(t[0], 'True', 'False', 'None')
                            or _op(t[0], '...'))


def _t_deadexpr(P):
    for k, ll in enumerate(P.lls):
        t = ll.toks
        f = P.scope[k]
        if ll.indent == 0 or not _lit_stmt(t) or not _in_def(P, f):
            continue
        if t[0].kind == 'STRING' and k == f + 1:
            continue  # docstring
        if _has_sibling(P, k):
            return [(ll.start, ll.end, '')]
        return [(t[0].start, t[-1].end, 'pass')]
    return None


def _t_continue(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) != 1 or not _nm(t[0], 'continue'):
            continue
        j = k - 1
        while j >= 0 and lls[j].indent >= ll.indent:
            j -= 1
        if (j >= 0 and _is_header(lls[j]) and _head_word(lls[j]) in ('for', 'while')
                and lls[j + 1].indent == ll.indent and P.bend[j] == k + 1
                and _has_sibling(P, k)):
            return [(ll.start, ll.end, '')]
    return None


def _func_names(P, f):
    """Name counts in the body of f, whether it introspects, and names bound by `as`."""
    cnt, bad, asn = collections.Counter(), False, set()
    for m in range(f + 1, P.bend[f]):
        t = P.lls[m].toks
        for idx, x in enumerate(t):
            if x.kind != 'NAME':
                continue
            cnt[x.text] += 1
            bad = bad or x.text in _INTROSPECT or x.text == _DIMP
            if x.text == 'as' and idx + 1 < len(t) and t[idx + 1].kind == 'NAME':
                asn.add(t[idx + 1].text)
        cnt.update(_fstr_words(t))
    return cnt, bad, asn


def _pure(toks, safe, d=0):
    """Can evaluating toks never raise or have a side effect?"""
    if not toks or d > 20:
        return False
    if len(toks) == 1:
        x = toks[0]
        if x.kind == 'NAME':
            return x.text in safe or x.text in ('True', 'False', 'None')
        if x.kind == 'NUMBER':
            return True
        if x.kind == 'STRING':
            return not _fstr(x)
        return _op(x, '...')
    if all(x.kind == 'STRING' for x in toks):
        return not any(_fstr(x) for x in toks)
    if _ceval(toks)[0]:
        return True
    parts = _split_top(toks)
    if len(parts) == 1:
        if not (_op(toks[0], '(', '[') and _match(toks, 0) == len(toks) - 1):
            return False
        if len(toks) == 2:
            return True
        parts = _split_top(toks[1:-1])
    if len(parts) > 1 and not parts[-1]:
        parts = parts[:-1]
    return all(p and _pure(p, safe, d + 1) for p in parts)


def _t_deadstore(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        y = _assign_name(t)
        f = P.scope[k]
        if y is None or ll.indent == 0 or not _rhs_ok(t[2:]) or not _in_def(P, f):
            continue
        cnt, bad, asn = _func_names(P, f)
        if bad or cnt[y] != 1:
            continue
        if _pure(t[2:], (_params(lls[f]) | _sure_locals(P, f, k)) - asn):
            return [_drop(P, k, k + 1)]
    return None


def _simple_params(toks):
    """Parameters whose defaults cannot raise or have side effects."""
    if any(_op(x, *_OPEN) for x in toks):
        return False
    parts = _split_top(toks)
    if parts and not parts[-1]:
        parts = parts[:-1]
    for p in parts:
        tx = [x.text for x in p]
        if tx in (['*'], ['/']):
            continue
        if len(p) == 2 and tx[0] in ('*', '**') and p[1].kind == 'NAME':
            continue
        if len(p) == 1 and p[0].kind == 'NAME' and tx[0] not in _KW:
            continue
        if len(p) == 3 and p[0].kind == 'NAME' and tx[1] == '=':
            dv = p[2]
            if (dv.kind == 'NUMBER' or _nm(dv, 'True', 'False', 'None')
                    or (dv.kind == 'STRING' and not _fstr(dv))):
                continue
        return False
    return True


def _t_deadfunc(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 5 or not _is_header(ll):
            continue
        if not _nm(t[0], 'def') or t[1].kind != 'NAME' or t[2].text != '(' or t[-2].text != ')':
            continue
        if _match(t, 2) != len(t) - 2 or (k > 0 and lls[k - 1].toks[0].text == '@'):
            continue
        f = P.scope[k]
        if not _in_def(P, f) or not _simple_params(list(t[3:-2])):
            continue
        cnt, bad, _ = _func_names(P, f)
        if not bad and cnt[t[1].text] == 1:
            return [_drop(P, k, P.bend[k])]
    return None


# ---------------- constant folding ----------------

def _try_fold(toks):
    if not toks or not _fold_worth(toks):
        return None
    ok, v = _ceval(toks)
    return (toks[0].start, toks[-1].end, _fmt(v)) if ok else None


def _t_cfold(P):
    """Fold a whole constant expression: a return value, condition, RHS or bracket content."""
    for ll in P.lls:
        t = ll.toks
        n = len(t)
        if any(_op(x, ';') for x in t):
            continue
        spans = []
        h = t[0]
        if _nm(h, 'return'):
            if n > 1:
                spans.append((1, n))
        elif _nm(h, 'if', 'elif', 'while'):
            ci = _cond_split(t)
            if ci is not None and ci > 1:
                spans.append((1, ci))
        elif (n > 2 and h.kind == 'NAME' and h.text not in _KW and _op(t[1], '=', *_AUG)
              and _rhs_ok(t[2:])):
            spans.append((2, n))
        for i, x in enumerate(t):
            if _op(x, *_OPEN):
                j = _match(t, i)
                if j is not None and j > i + 1:
                    spans.append((i + 1, j))
        for a, b in spans:
            e = _try_fold(t[a:b])
            if e is not None:
                return [e]
    return None


def _calc(x, op, y):
    """Fold one literal pair; string repeat counts must be non-negative ints."""
    if op == '*' and isinstance(x, str) != isinstance(y, str):
        c = y if isinstance(x, str) else x
        if not isinstance(c, int) or c < 0:
            return None
    try:
        return _binop(x, op, y)
    except _Bad:
        return None


def _prev_ok(p, o):
    """May `a o b` be folded given the token p before it?"""
    if p is None or (p.kind in ('OP', 'NAME') and p.text in _ARITH_PREV):
        return True
    if p.kind != 'OP':
        return False
    if p.text in ('**', '~'):
        return o == '**'
    if p.text in ('-', '+') and o in ('//', '%'):
        return False
    pp = _BPREC.get(p.text)
    return pp is not None and pp < _BPREC[o]


def _next_ok(n, o):
    """May `a o b` be folded given the token n after it?"""
    if n is None or (n.kind in ('OP', 'NAME') and n.text in _ARITH_NEXT):
        return True
    if n.kind != 'OP' or n.text == '**':
        return False
    np_ = _BPREC.get(n.text)
    return np_ is not None and np_ <= _BPREC[o]


def _t_fold(P):
    """Fold one `literal op literal` pair inside a larger expression."""
    for ll in P.lls:
        t = ll.toks
        for i in range(len(t) - 2):
            a, o, b = t[i], t[i + 1], t[i + 2]
            if (not _op(o, *_FOLDOPS) or a.kind not in ('NUMBER', 'STRING')
                    or b.kind not in ('NUMBER', 'STRING')):
                continue
            x, y = _lit(a), _lit(b)
            p = t[i - 1] if i > 0 else None
            n = t[i + 3] if i + 3 < len(t) else None
            if x is None or y is None or not _prev_ok(p, o.text) or not _next_ok(n, o.text):
                continue
            r = _calc(x, o.text, y)
            if r is not None:
                return [(a.start, b.end, _fmt(r))]
    return None


# ---------------- driver ----------------

_TRANSFORMS = (_t_imports, _t_unreach, _t_const, _t_retnone, _t_pass,
               _t_deadexpr, _t_continue, _t_deadstore, _t_deadfunc,
               _t_temp, _t_cfold, _t_fold)


def _step(src):
    """Apply the first transform that finds something; None when nothing applies."""
    P = _parse(src)
    for fn in _TRANSFORMS:
        try:
            edits = fn(P)
        except _Bad:
            edits = None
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
    return cur
```

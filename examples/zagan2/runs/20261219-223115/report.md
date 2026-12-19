# 召喚報告：shrink_code

- AI 來源：信箱模式（題目寫到 zagan4/，由外部 AI 回答）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 回傳的是語法正確的 Python 程式碼字串
- R2 語法節點數不會比原本多
- R3 原本最外層的每個函式都還在，名稱和參數都沒變，也沒有多出新的
- R4 不引入原本沒有的模組
- R5 行為不變：用同一串呼叫去跑原本和新的程式碼，每次的回傳值和例外種類都一樣
- R6 節點數沒有變少時，要原樣回傳輸入的字串，一個字都不改

## 底稿（改良模式）

- goetia/hunters/zagan_v2.py：不通過；縮短 20/24（門檻 22），弄壞 0 段，保留題縮短 8/12

## 每次嘗試

### 第 1 次：通過
- 題庫：縮短 24/24（門檻 22），弄壞 0 段，保留題縮短 10/12
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 不用 AI 的精煉器

- 大小 21633 → 21623，採用
- 重審：通過；縮短 24/24（門檻 22），弄壞 0 段，保留題縮短 10/12

## 精煉

- 大小 21623 → 17805，採用精煉版

## 最終程式碼

```python
import re
import collections
import math
import operator

# Known module names and attribute names, kept as plain strings so that no
# imported module object is ever handled as a value.
_MODNAMES = frozenset((
    'bisect collections dataclasses decimal enum fractions functools heapq '
    'itertools math operator re statistics string typing').split())

_ATTR_RAW = {
    'bisect': 'bisect bisect_left bisect_right insort insort_left insort_right',
    'collections': 'namedtuple deque defaultdict OrderedDict Counter ChainMap '
                   'UserDict UserList UserString abc',
    'dataclasses': 'dataclass field fields asdict astuple make_dataclass replace '
                   'is_dataclass FrozenInstanceError InitVar MISSING',
    'decimal': 'Decimal getcontext setcontext localcontext Context InvalidOperation '
               'DivisionByZero ROUND_HALF_UP ROUND_HALF_EVEN ROUND_DOWN ROUND_UP '
               'ROUND_FLOOR ROUND_CEILING ROUND_HALF_DOWN ROUND_05UP DecimalException '
               'Inexact Rounded Overflow Underflow BasicContext ExtendedContext '
               'DefaultContext',
    'enum': 'Enum IntEnum Flag IntFlag auto unique EnumMeta',
    'fractions': 'Fraction',
    'functools': 'reduce partial partialmethod lru_cache wraps update_wrapper '
                 'total_ordering cmp_to_key singledispatch singledispatchmethod '
                 'cached_property cache WRAPPER_ASSIGNMENTS WRAPPER_UPDATES',
    'heapq': 'heappush heappop heapify heapreplace heappushpop nlargest nsmallest merge',
    'itertools': 'accumulate chain combinations combinations_with_replacement compress '
                 'count cycle dropwhile filterfalse groupby islice permutations product '
                 'repeat starmap takewhile tee zip_longest',
    'math': 'acos acosh asin asinh atan atan2 atanh ceil comb copysign cos cosh degrees '
            'dist e erf erfc exp expm1 fabs factorial floor fmod frexp fsum gamma gcd '
            'hypot inf isclose isfinite isinf isnan isqrt lcm ldexp lgamma log log10 '
            'log1p log2 modf nan nextafter perm pi pow prod radians remainder sin sinh '
            'sqrt tan tanh tau trunc ulp',
    'operator': 'add sub mul truediv floordiv mod pow neg pos abs inv invert lshift '
                'rshift and_ or_ xor not_ truth is_ is_not eq ne lt le gt ge itemgetter '
                'attrgetter methodcaller concat contains countOf indexOf getitem setitem '
                'delitem length_hint iadd isub imul itruediv ifloordiv imod ipow iand '
                'ior ixor ilshift irshift iconcat index matmul imatmul',
    're': 'compile search match fullmatch split findall finditer sub subn escape purge '
          'error Pattern Match RegexFlag IGNORECASE I MULTILINE M DOTALL S VERBOSE X '
          'ASCII A UNICODE U LOCALE L',
    'statistics': 'mean median median_low median_high median_grouped mode multimode '
                  'pstdev pvariance stdev variance harmonic_mean geometric_mean fmean '
                  'quantiles NormalDist StatisticsError',
    'string': 'ascii_letters ascii_lowercase ascii_uppercase digits hexdigits octdigits '
              'punctuation printable whitespace capwords Template Formatter',
    'typing': 'Any Callable Dict List Optional Set Tuple Union Iterable Iterator Sequence '
              'Mapping FrozenSet Type TypeVar Generic NamedTuple Deque DefaultDict '
              'Counter Generator Hashable Sized Collection Container MutableMapping '
              'MutableSequence MutableSet AbstractSet cast overload NoReturn ClassVar '
              'Final Literal Protocol TypedDict SupportsInt SupportsFloat TYPE_CHECKING',
}
_MODATTR = {k: frozenset(v.split()) for k, v in _ATTR_RAW.items()}
_ABC_NAMES = frozenset((
    'Iterable Iterator Sequence Mapping MutableMapping MutableSequence Set MutableSet '
    'Hashable Sized Container Callable Collection Generator Reversible KeysView '
    'ItemsView ValuesView MappingView Awaitable Coroutine AsyncIterable AsyncIterator '
    'AsyncGenerator').split())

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
_FROM_RAW = {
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
}
_FROM = {k: frozenset(v.split()) for k, v in _FROM_RAW.items()}
_IMPORT_RISK = frozenset(('globals', 'locals', 'vars', 'eval', 'exec', 'getattr',
                          'importlib', 'modules', 'dir'))

_KW = frozenset((
    'False None True and as assert async await break class continue def del '
    'elif else except finally for from global if import in is lambda nonlocal '
    'not or pass raise return try while with yield').split())
_CONSTS = {'True': True, 'False': False, 'None': None}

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
_DUNDER = '__'
_DIMP = _DUNDER + 'import' + _DUNDER
_CLAUSES = frozenset(('elif', 'else', 'except', 'finally'))
_TERMS = frozenset(('return', 'raise', 'continue', 'break'))
_INTROSPECT = frozenset(('locals', 'vars', 'eval', 'exec', 'dir', 'globals',
                         'nonlocal', 'global', 'del'))
_SAFE_BUILTINS = frozenset((
    'abs', 'all', 'any', 'ascii', 'bin', 'bool', 'bytearray', 'bytes',
    'callable', 'chr', 'dict', 'divmod', 'enumerate', 'filter', 'float',
    'format', 'frozenset', 'hash', 'hex', 'id', 'int', 'isinstance',
    'issubclass', 'iter', 'len', 'list', 'map', 'max', 'min', 'next', 'object',
    'oct', 'ord', 'pow', 'print', 'range', 'repr', 'reversed', 'round', 'set',
    'slice', 'sorted', 'str', 'sum', 'tuple', 'type', 'zip',
    'Exception', 'ValueError', 'TypeError', 'KeyError', 'IndexError',
    'RuntimeError', 'ZeroDivisionError', 'AttributeError', 'StopIteration',
    'NotImplementedError', 'ArithmeticError', 'LookupError', 'AssertionError',
    'OverflowError'))
_REALOPS = frozenset(('+', '-', '*', '/', '//', '%', '**', '@', '<', '>',
                      '<=', '>=', '==', '!=', '|', '&', '^', '<<', '>>'))
_CMPOPS = frozenset(('<', '>', '<=', '>=', '==', '!='))
_FOLDOPS = frozenset(('+', '-', '*', '/', '//', '%', '**'))
_BINFN = {'+': operator.add, '-': operator.sub, '*': operator.mul,
          '/': operator.truediv, '//': operator.floordiv, '%': operator.mod,
          '**': operator.pow, '<<': operator.lshift, '>>': operator.rshift,
          '&': operator.and_, '|': operator.or_, '^': operator.xor}
_CMPFN = {'==': operator.eq, '!=': operator.ne, '<': operator.lt,
          '>': operator.gt, '<=': operator.le, '>=': operator.ge}
# Binary operator levels of the constant evaluator, loosest first.
_LEVELS = (('|',), ('^',), ('&',), ('<<', '>>'), ('+', '-'), ('*', '/', '//', '%'))
_BPREC = {'|': -3, '^': -2, '&': -1, '<<': 0, '>>': 0, '+': 1, '-': 1,
          '*': 2, '/': 2, '//': 2, '%': 2, '@': 2, '**': 4}
_ARITH_PREV = frozenset((
    '(', '[', '{', ',', '=', ':', ';', ':=', '->', 'return', 'if', 'elif',
    'while', 'and', 'or', 'not', 'in', 'else', 'yield', 'assert')) | _AUG | _CMPOPS
_ARITH_NEXT = frozenset((
    ')', ']', '}', ',', ':', ';', 'if', 'else', 'and', 'or', 'for', 'in',
    'not')) | _CMPOPS
_CMP_PREV = frozenset((
    '(', '[', '{', ',', '=', ':', ';', ':=', 'return', 'if', 'elif', 'while',
    'and', 'or', 'not', 'else', 'yield', 'assert')) | _AUG
_CMP_NEXT = frozenset((')', ']', '}', ',', ':', ';', 'if', 'else', 'and',
                       'or', 'for'))
_HARD = frozenset(('and', 'or', 'if', 'else', 'lambda', 'yield', 'await', 'for',
                   'async'))
_BOOLFUNCS = frozenset(('isinstance', 'issubclass', 'callable'))
_LIM = 2 ** 64

Tok = collections.namedtuple('Tok', 'kind text start end')
LL = collections.namedtuple('LL', 'toks indent start end')
Prog = collections.namedtuple('Prog', 'src lls isl bend scope memo')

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
    return x.kind == 'OP' and x.text in texts


def _nm(x, *texts):
    return x.kind == 'NAME' and x.text in texts


def _asg(x):
    # `=` or an augmented assignment operator.
    return x.kind == 'OP' and (x.text == '=' or x.text in _AUG)


def _semi(toks):
    return any(_op(x, ';') for x in toks)


def _edge(x, allowed):
    # True at the edge of a line, or when token x is one of `allowed`.
    return x is None or (x.kind in ('OP', 'NAME') and x.text in allowed)


def _str_prefix(s):
    return re.match('[^\'"]*', s).group()


def _is_f(x):
    return x.kind == 'STRING' and 'f' in _str_prefix(x.text).lower()


def _plain_atom(x, safe=()):
    # A literal (not an f-string) or a name from `safe`: cannot fail or have effects.
    if x.kind == 'NAME':
        return x.text in _CONSTS or (x.text in safe and x.text not in _KW)
    return x.kind == 'NUMBER' or (x.kind == 'STRING' and not _is_f(x))


def _scan(toks, start=0):
    # Yield (index, token, bracket depth) for every token except the brackets.
    depth = 0
    for i in range(start, len(toks)):
        x = toks[i]
        if x.kind == 'OP' and x.text in _OPEN:
            depth += 1
        elif x.kind == 'OP' and x.text in _CLOSE:
            depth -= 1
        else:
            yield i, x, depth


def _match(t, i):
    # Index of the bracket closing the one at t[i].
    depth = 0
    for j in range(i, len(t)):
        x = t[j]
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
                if depth == 0:
                    return j


def _split_top(toks):
    # Split on top-level commas.
    parts = [[]]
    depth = 0
    for x in toks:
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
            elif x.text == ',' and depth == 0:
                parts.append([])
                continue
        parts[-1].append(x)
    return parts


def _top(toks):
    # Tokens at bracket depth 0 (the brackets themselves are left out).
    return [x for _, x, depth in _scan(toks) if depth == 0]


def _fstr_words(toks):
    out = collections.Counter()
    for x in toks:
        if _is_f(x):
            out.update(_NAME_RE.findall(x.text))
    return out


# ---------------- tokenizer and line structure ----------------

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
    # Returns the tokens and the set of line starts that lie inside strings.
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
        op = next((cand for cand in _OPS if src.startswith(cand, i)), None)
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
    return len(t) > 1 and _op(t[-1], ':')


def _is_def(ll):
    return _is_header(ll) and _head_word(ll) == 'def'


def _def_name(ll):
    t = ll.toks
    i = 1 if t[0].text == 'def' else 2
    if i < len(t) and t[i].kind == 'NAME':
        return t[i].text


def _parse(src):
    # Logical lines, the end of each line's block, and each line's enclosing def/class.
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
    return Prog(src, lls, isl, bend, scope, {})


def _def_scope(P, k):
    # Index of the def that directly encloses line k, or None.
    f = P.scope[k]
    if f >= 0 and _is_def(P.lls[f]):
        return f


def _params(ll):
    # Names in parameter positions of the first bracket pair of the line.
    t = ll.toks
    i = 0
    while i < len(t) and t[i].text != '(':
        i += 1
    names = set()
    depth = 0
    expect = True
    lam = False
    for x in t[i:]:
        if x.kind == 'OP' and x.text in _OPEN:
            depth += 1
            if depth == 1:
                continue
        elif x.kind == 'OP' and x.text in _CLOSE:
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
    lls = P.lls
    ind = lls[k].indent
    j = k - 1
    while j >= 0 and lls[j].indent >= ind:
        j -= 1
    hi = P.bend[j] if j >= 0 else len(lls)
    return [m for m in range(j + 1, hi) if lls[m].indent == ind]


def _has_sibling(P, k):
    return any(m != k for m in _siblings(P, k))


def _drop(P, a, b):
    # Delete lines a..b-1, leaving `pass` when they were the whole block.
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


def _unwrap(P, h, end, ind, edits):
    # Delete header line h and dedent its body (lines h+1 .. end-1) to `ind`.
    edits.append((P.lls[h].start, P.lls[h + 1].start, ''))
    return _dedent(P, h + 1, end, P.lls[h + 1].indent - ind, edits)


def _apply(src, edits):
    edits = sorted(edits, key=lambda x: (x[0], x[1]))
    for i in range(len(edits) - 1):
        if edits[i][1] > edits[i + 1][0]:
            raise _Bad()
    for s, e, t in reversed(edits):
        src = src[:s] + t + src[e:]
    return src


# ---------------- binding analysis ----------------

def _precise_bound(ll):
    # Every name the line may bind.
    t = ll.toks
    n = len(t)
    names = set()
    for idx, x, depth in _scan(t):
        if x.kind == 'OP':
            if x.text == ':=':
                if idx > 0 and t[idx - 1].kind == 'NAME':
                    names.add(t[idx - 1].text)
            elif depth == 0 and _asg(x):
                names.update(z.text for z in t[:idx] if z.kind == 'NAME')
            continue
        if x.kind != 'NAME':
            continue
        w = x.text
        if w in ('as', 'def', 'class'):
            if idx + 1 < n and t[idx + 1].kind == 'NAME':
                names.add(t[idx + 1].text)
        elif w in ('import', 'global', 'nonlocal', 'del'):
            names.update(z.text for z in t[idx + 1:] if z.kind == 'NAME')
        elif w in ('for', 'lambda'):
            d2 = 0
            for z in t[idx + 1:]:
                if z.kind == 'OP' and z.text in _OPEN:
                    d2 += 1
                elif z.kind == 'OP' and z.text in _CLOSE:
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
    # Is `name` a parameter, or plainly assigned in f outside the segment?
    if name in params:
        return True
    for m in range(f + 1, P.bend[f]):
        if m in segset or P.scope[m] != f:
            continue
        t = P.lls[m].toks
        if len(t) >= 2 and _nm(t[0], name) and _asg(t[1]):
            return True
        if len(t) >= 3 and t[0].text == 'for' and _nm(t[1], name) and t[2].text == 'in':
            return True
    return False


def _seg_ok(P, f, seg):
    # Can lines `seg` of def f go without changing how any other line sees a name?
    if f < 0 or not _is_def(P.lls[f]):
        return False
    segset = set(seg)
    lines = [P.lls[m] for m in seg]
    if any(_nm(x, 'yield', 'await', 'global', 'nonlocal') for ll in lines for x in ll.toks):
        return False
    cands = set()
    for ll in lines:
        cands |= _precise_bound(ll)
    cands -= _KW
    outside = collections.Counter()
    for m in range(f, P.bend[f]):
        if m not in segset:
            outside.update(x.text for x in P.lls[m].toks if x.kind == 'NAME')
            outside.update(_fstr_words(P.lls[m].toks))
    params = _params(P.lls[f])
    return not any(outside[nm] and not _strict_local(P, f, nm, segset, params)
                   for nm in cands)


def _sure_locals(P, f, k):
    # Names plainly assigned earlier at the same indent inside def f.
    lls = P.lls
    ind = lls[k].indent
    out = set()
    for j in range(k - 1, f, -1):
        lj = lls[j]
        if lj.indent < ind:
            break
        tj = lj.toks
        if (lj.indent == ind and len(tj) >= 3 and tj[0].kind == 'NAME'
                and tj[0].text not in _KW and _op(tj[1], '=')):
            out.add(tj[0].text)
    return out


def _func_names(P, f):
    # Name counts in f's body, whether it introspects, and its `as` targets.
    cnt = collections.Counter()
    bad = False
    asn = set()
    for m in range(f + 1, P.bend[f]):
        t = P.lls[m].toks
        for idx, x in enumerate(t):
            if x.kind == 'NAME':
                cnt[x.text] += 1
                if x.text in _INTROSPECT or x.text == _DIMP:
                    bad = True
                if x.text == 'as' and idx + 1 < len(t) and t[idx + 1].kind == 'NAME':
                    asn.add(t[idx + 1].text)
        cnt.update(_fstr_words(t))
    return cnt, bad, asn


def _safe_names(P, f, k, asn):
    # Names surely bound at line k, so reading them cannot fail.
    return (_params(P.lls[f]) | _sure_locals(P, f, k)) - asn


def _defs_info(P):
    # (names safe to call, {alias: module} for plain module imports).
    bind = collections.Counter()
    allparams = set()
    for ll in P.lls:
        bind.update(_precise_bound(ll))
        if _is_def(ll):
            allparams |= _params(ll)

    def free(nm, times):
        return bind[nm] == times and nm not in allparams

    mods = {}
    for ll in P.lls:
        tx = [x.text for x in ll.toks]
        if (ll.indent == 0 and tx[0] == 'import' and len(tx) in (2, 4)
                and tx[1] in _MODATTR and (len(tx) == 2 or tx[2] == 'as')
                and free(tx[-1], 1)):
            mods[tx[-1]] = tx[1]
    calls = {nm for nm in _SAFE_BUILTINS if free(nm, 0)}
    defcount = collections.Counter(_def_name(ll) for ll in P.lls
                                   if ll.indent == 0 and _is_def(ll))
    calls.update(nm for nm, c in defcount.items() if nm and c == 1 and free(nm, 1))
    return calls, mods


def _info(P):
    # _defs_info(P), computed once per parsed program.
    if 'info' not in P.memo:
        P.memo['info'] = _defs_info(P)
    return P.memo['info']


# ---------------- unused imports ----------------

def _import_ok(mod, core, wide):
    # Is dropping this import known not to lose a side effect?
    if mod is None:
        parts = [p for p in core if p != '.']
        if not parts or any(_DUNDER in p for p in parts):
            return False
        if len(parts) == 1:
            return parts[0] in _MODNAMES or wide and parts[0] in _STD
        return parts == ['collections', 'abc'] or wide and '.'.join(parts) in _DOTTED
    if len(core) != 1 or _DUNDER in core[0]:
        return False
    name = core[0]
    if mod in _MODATTR:
        return name in _MODATTR[mod]
    if mod == 'collections.abc':
        return name in _ABC_NAMES
    return wide and name in _FROM.get(mod, ())


def _t_imports(P):
    cnt = collections.Counter()
    wide = True
    for ll in P.lls:
        for x in ll.toks:
            if x.kind == 'NAME':
                cnt[x.text] += 1
                if x.text in _IMPORT_RISK or x.text == _DIMP:
                    wide = False
        cnt.update(_fstr_words(ll.toks))
    for k, ll in enumerate(P.lls):
        t = ll.toks
        if not _nm(t[0], 'import', 'from'):
            continue
        if not all(x.kind == 'NAME' or _op(x, '(', ')', ',', '.') for x in t):
            continue
        paren = any(_op(x, '(', ')') for x in t)
        texts = [x.text for x in t if not _op(x, '(', ')')]
        own = collections.Counter(texts)
        if texts[0] == 'import':
            if paren:
                continue
            mod, body, prefix = None, texts[1:], 'import '
        else:
            if 'import' not in texts:
                continue
            ii = texts.index('import')
            mparts = texts[1:ii]
            if not mparts or mparts[0] == '.':
                continue
            mod = ''.join(mparts)
            if _DUNDER in mod:
                continue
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
            continue
        keep = []
        removed = False
        for it in items:
            if 'as' in it:
                ai = it.index('as')
                if len(it) != ai + 2:
                    break
                core, bound = it[:ai], it[ai + 1]
            else:
                core, bound = it, it[0]
            if not core:
                break
            if cnt[bound] - own[bound] <= 0 and _import_ok(mod, core, wide):
                removed = True
            else:
                keep.append(''.join(' as ' if s == 'as' else s for s in it))
        else:  # every item understood
            if removed:
                if keep:
                    return [(t[0].start, t[-1].end, prefix + ', '.join(keep))]
                return [_drop(P, k, k + 1)]


# ---------------- unreachable code ----------------

def _clause_end(P, m, d):
    # End of clause m when its body always leaves (return/raise/...), else None.
    lls = P.lls
    ll = lls[m]
    ct = ll.toks
    if _semi(ct):
        return
    if _is_header(ll):
        b = P.bend[m]
        if b == m + 1:
            return
        bind = lls[m + 1].indent
        last = None
        for s in range(m + 1, b):
            if lls[s].indent == bind and lls[s].toks[0].text not in _CLAUSES:
                last = s
        if last is None or _term_end(P, last, d + 1) is None:
            return
        return b
    for i, x, depth in _scan(ct):
        if depth == 0 and _op(x, ':'):
            if i + 1 < len(ct) and _nm(ct[i + 1], *_TERMS):
                return m + 1
            return


def _while_forever_end(P, k):
    # `while <truthy const>:` with no `break` inside and no else clause:
    # control never reaches the statement after it.
    lls = P.lls
    ll = lls[k]
    t = ll.toks
    if not _is_header(ll) or _semi(t):
        return
    ci = _cond_split(t)
    if ci != len(t) - 1 or ci < 2 or _cond_val(t[1:ci]) is not True:
        return
    b = P.bend[k]
    if b == k + 1 or any(_nm(x, 'break') for m in range(k + 1, b) for x in lls[m].toks):
        return
    if b < len(lls) and lls[b].indent == ll.indent and lls[b].toks[0].text == 'else':
        return
    return b


def _term_end(P, k, d):
    # Index just past statement k when control can never fall out of it.
    if d > 40:
        return
    lls = P.lls
    t = lls[k].toks
    if t[0].kind != 'NAME':
        return
    w = t[0].text
    if w in _TERMS:
        return None if _semi(t) else k + 1
    if w == 'while':
        return _while_forever_end(P, k)
    if w != 'if':
        return
    ind = lls[k].indent
    m = k
    while True:
        e = _clause_end(P, m, d)
        if e is None:
            return
        if lls[m].toks[0].text == 'else':
            return e
        if e >= len(lls) or lls[e].indent != ind or lls[e].toks[0].text not in ('elif', 'else'):
            return
        m = e


def _t_unreach(P):
    lls = P.lls
    total = len(lls)
    for k, ll in enumerate(lls):
        if ll.indent == 0 or ll.toks[0].text in _CLAUSES:
            continue
        e = _term_end(P, k, 0)
        if e is None or e >= total:
            continue
        ind = ll.indent
        if lls[e].indent != ind or lls[e].toks[0].text in _CLAUSES:
            continue
        j = e
        while j < total and lls[j].indent >= ind:
            j += 1
        if _seg_ok(P, P.scope[k], list(range(e, j))):
            return [(lls[e].start, lls[j - 1].end, '')]


# ---------------- literals and constant expressions ----------------

def _num(s):
    if _DEC_RE.fullmatch(s):
        try:
            return int(s.replace('_', ''))
        except ValueError:
            return
    if (_FLT_RE.fullmatch(s) and any(c.isdigit() for c in s)
            and ('.' in s or 'e' in s or 'E' in s)):
        try:
            v = float(s.replace('_', ''))
        except ValueError:
            return
        if math.isfinite(v):
            return v


def _truth(tok):
    if tok.kind == 'NAME':
        if tok.text in _CONSTS:
            return bool(_CONSTS[tok.text])
        return
    if tok.kind == 'NUMBER':
        v = _num(tok.text)
        if v is not None:
            return v != 0


def _lit(tok):
    # Value of a number or a simple one-line string literal, else None.
    if tok.kind == 'NUMBER':
        return _num(tok.text)
    if tok.kind == 'STRING':
        s = tok.text
        if (len(s) >= 2 and s[0] in '\'"' and s[-1] == s[0] and '\\' not in s
                and '\n' not in s and not s.startswith(s[0] * 3)):
            body = s[1:-1]
            if s[0] not in body:
                return body


def _chk(v):
    # Accept only small, finite None/bool/int/float/str values.
    if v is None or isinstance(v, bool):
        return v
    if isinstance(v, int):
        if abs(v) >= _LIM:
            raise _Bad()
        return v
    if isinstance(v, float):
        if not math.isfinite(v):
            raise _Bad()
        return v
    if isinstance(v, str):
        if len(v) > 200:
            raise _Bad()
        return v
    raise _Bad()


def _binop(x, o, y):
    if x is None or y is None:
        raise _Bad()
    xs = isinstance(x, str)
    ys = isinstance(y, str)
    if xs or ys:
        if o == '*' and xs != ys:
            c = x if ys else y
            if isinstance(c, float) or c > 1000:
                raise _Bad()
        elif not (o == '+' and xs and ys):
            raise _Bad()
    elif o == '**':
        if isinstance(x, int) and isinstance(y, int):
            if y > 64 or abs(x).bit_length() * max(y, 0) > 64:
                raise _Bad()
    elif o in ('<<', '>>', '&', '|', '^'):
        if isinstance(x, float) or isinstance(y, float):
            raise _Bad()
        if o in ('<<', '>>') and (y < 0 or y > 64):
            raise _Bad()
    try:
        r = _BINFN[o](x, y)
    except (ArithmeticError, ValueError, TypeError):
        raise _Bad()
    return _chk(r)


def _unary(o, v):
    if v is None or isinstance(v, str):
        raise _Bad()
    if o == '~' and isinstance(v, (float, bool)):
        raise _Bad()
    try:
        if o == '-':
            r = -v
        elif o == '+':
            r = +v
        else:
            r = ~v
    except (ArithmeticError, ValueError, TypeError):
        raise _Bad()
    return _chk(r)


def _cmpv(x, o, y):
    if o not in ('==', '!='):
        if x is None or y is None or isinstance(x, str) != isinstance(y, str):
            raise _Bad()
    try:
        return _CMPFN[o](x, y)
    except TypeError:
        raise _Bad()


class _CE(object):
    # Recursive-descent evaluator for constant expressions; raises _Bad on
    # anything it cannot evaluate exactly as Python would.
    def __init__(self, toks):
        self.t = toks
        self.i = 0
        self.d = 0

    def peek(self):
        if self.i < len(self.t):
            return self.t[self.i]

    def at(self, text):
        x = self.peek()
        return x is not None and x.kind in ('OP', 'NAME') and x.text == text

    def op_in(self, ops):
        x = self.peek()
        if x is not None and x.kind == 'OP' and x.text in ops:
            self.i += 1
            return x.text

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
        items = [self.binary()]
        ops = []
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
        # Left-associative operators of level `lvl` of _LEVELS.
        nxt = lvl + 1
        v = self.binary(nxt) if nxt < len(_LEVELS) else self.factor()
        while True:
            o = self.op_in(_LEVELS[lvl])
            if o is None:
                return v
            v = _binop(v, o, self.binary(nxt) if nxt < len(_LEVELS) else self.factor())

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
        if self.op_in(('**',)):
            v = _binop(v, '**', self.factor())
        return v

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
            v = _lit(x)
            if v is None:
                raise _Bad()
            while True:
                y = self.peek()
                if y is None or y.kind != 'STRING':
                    break
                w = _lit(y)
                if w is None:
                    raise _Bad()
                v = v + w
                self.i += 1
            return _chk(v)
        if x.kind == 'NAME' and x.text in _CONSTS:
            return _CONSTS[x.text]
        if x.kind == 'OP' and x.text == '(':
            v = self.or_()
            if not self.at(')'):
                raise _Bad()
            self.i += 1
            return v
        raise _Bad()


def _ceval(toks):
    # (True, value) for a constant expression, else (False, None).
    try:
        return True, _CE(list(toks)).full()
    except Exception:
        return False, None


def _fold_worth(toks):
    # At least two literal operands, or any `not`.
    n = 0
    prev_str = False
    for x in toks:
        if x.kind == 'STRING':
            if not prev_str:
                n += 1
            prev_str = True
            continue
        prev_str = False
        if x.kind == 'NUMBER' or _nm(x, *_CONSTS):
            n += 1
        elif _nm(x, 'not'):
            return True
    return n >= 2


# ---------------- constant conditions ----------------

def _cond_split(t):
    # Index of the colon ending the header of a compound statement.
    for i, x, depth in _scan(t, 1):
        if depth == 0 and _op(x, ':'):
            return i


def _cond_val(toks):
    if len(toks) == 1:
        v = _truth(toks[0])
        if v is not None:
            return v
    ok, v = _ceval(toks)
    if ok:
        return bool(v)


def _chain(P, bk, ind):
    # The elif/else clauses after an if block: (line, end, has_block).
    lls = P.lls
    chain = []
    m = bk
    while m < len(lls) and lls[m].indent == ind and lls[m].toks[0].text in ('elif', 'else'):
        cb = _is_header(lls[m])
        ce = P.bend[m] if cb else m + 1
        chain.append((m, ce, cb))
        if lls[m].toks[0].text == 'else':
            break
        m = ce
    return chain


def _t_const(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 3 or not _nm(t[0], 'if', 'while', 'elif'):
            continue
        ci = _cond_split(t)
        if ci is None or ci < 2:
            continue
        val = _cond_val(t[1:ci])
        f = _def_scope(P, k)
        if val is None or f is None:
            continue
        ind = ll.indent
        block = ci == len(t) - 1
        bk = P.bend[k] if block else k + 1
        if block and bk == k + 1:
            continue
        chain = _chain(P, bk, ind)
        later = [m for a, b, _ in chain for m in range(a, b)]
        cut = [(lls[chain[0][0]].start, lls[chain[-1][1] - 1].end, '')] if chain else []
        kw = t[0].text
        if val and kw != 'while':
            # Always taken: keep this branch, drop the elif/else clauses after it.
            if later and not _seg_ok(P, f, later):
                continue
            if kw == 'elif':
                return [(t[0].start, t[ci].end, 'else:')] + cut
            edits = cut
            if not block:
                edits.append((t[0].start, t[ci + 1].start, ''))
            elif not _unwrap(P, k, bk, ind, edits):
                continue
            return edits
        # Never taken.
        if (kw == 'while' and (val or chain)) or not _seg_ok(P, f, list(range(k, bk))):
            continue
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
            if ce == m + 1 or not _unwrap(P, m, ce, ind, edits):
                continue
        elif len(ct) < 3 or ct[1].text != ':':
            continue
        else:
            edits.append((ct[0].start, ct[2].start, ''))
        return edits


# ---------------- temp inlining ----------------

def _rhs_ok(rest):
    for _, x, depth in _scan(rest):
        if x.kind == 'OP':
            if x.text in (';', ':=') or (depth == 0 and _asg(x)):
                return False
        elif _nm(x, 'yield', 'await'):
            return False
    return True


def _for_in(t):
    # Index of the top-level `in` of a `for` header.
    for i, x, depth in _scan(t, 1):
        if depth == 0 and _nm(x, 'in'):
            return i


def _region(s, ll):
    # (lo, hi, kind): the part of statement s where a temp may be substituted.
    h = s[0]
    if h.kind != 'NAME':
        return
    w = h.text
    n = len(s)
    if w == 'return':
        return (1, n, 'ret')
    if w == 'raise':
        return (1, n, 'other')
    if w == 'if':
        return (1, n - 1, 'other') if _is_header(ll) else None
    if w == 'for':
        i = _for_in(s) if _is_header(ll) else None
        return None if i is None else (i + 1, n - 1, 'other')
    if w in _KW:
        return
    marks = [i for i, x, depth in _scan(s)
             if depth == 0 and x.kind == 'OP'
             and (x.text in ('=', ':', ':=') or x.text in _AUG)]
    if not marks:
        return (0, n, 'other')
    if marks == [1] and n > 2:
        if s[1].text == '=':
            return (2, n, 'asg')
        if s[1].text in _AUG:
            return (2, n, 'aug')


def _mod_has(mods, alias, attr):
    return (_DUNDER not in attr and alias in mods
            and attr in _MODATTR.get(mods[alias], ()))


def _prefix_ok(pre, loads, calls, mods):
    # The tokens evaluated before the temp's use must have no effects and no
    # exceptions that could now come in a different order.
    i = 0
    n = len(pre)
    depth = 0
    pending = set()
    prev_unary = False
    while i < n:
        x = pre[i]
        nx = pre[i + 1] if i + 1 < n else None
        if x.kind == 'OP' and x.text in _OPEN:
            depth += 1
            i += 1
            prev_unary = False
            continue
        if _op(x, '-', '+', '~') or _nm(x, 'not'):
            i += 1
            prev_unary = True
            continue
        if nx is not None and x.kind == 'NAME' and x.text not in _KW and nx.kind == 'OP':
            if (nx.text == '(' and x.text in calls) or (nx.text == '[' and x.text in loads):
                depth += 1
                i += 2
                prev_unary = False
                continue
            if nx.text == '=' and i > 0 and _op(pre[i - 1], '(', ','):
                i += 2
                prev_unary = False
                continue
            if (nx.text == '.' and x.text in mods and i + 3 < n
                    and pre[i + 2].kind == 'NAME' and _op(pre[i + 3], '(')
                    and _mod_has(mods, x.text, pre[i + 2].text)):
                depth += 1
                i += 4
                prev_unary = False
                continue
        if (nx is not None and nx.kind == 'OP' and (nx.text == ',' or nx.text in _REALOPS)
                and _plain_atom(x, loads)):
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
    # `y = E` right before the only use of y: substitute E there.
    lls = P.lls
    for k in range(len(lls) - 1):
        ll = lls[k]
        t = ll.toks
        if len(t) < 3 or t[0].kind != 'NAME' or t[0].text in _KW or not _op(t[1], '='):
            continue
        y = t[0].text
        rest = t[2:]
        if not _rhs_ok(rest):
            continue
        n2 = lls[k + 1]
        f = _def_scope(P, k)
        if n2.indent != ll.indent or f is None or P.scope[k + 1] != f:
            continue
        s = n2.toks
        if _semi(s):
            continue
        ypos = [i for i, x in enumerate(s) if _nm(x, y)]
        if len(ypos) != 1:
            continue
        yi = ypos[0]
        bad = False
        body_cnt = 0
        fw = collections.Counter()
        for m in range(f, P.bend[f]):
            for x in lls[m].toks:
                if x.kind == 'NAME':
                    if x.text in _INTROSPECT:
                        bad = True
                    if m > f and x.text == y:
                        body_cnt += 1
            fw.update(_fstr_words(lls[m].toks))
        if bad or fw[y]:
            continue
        rhs_cnt = sum(1 for x in rest if _nm(x, y))
        if body_cnt != 2 + rhs_cnt:
            continue
        params = _params(lls[f])
        reg = _region(s, n2)
        if reg is None:
            continue
        lo, hi, kind = reg
        if not lo <= yi < hi:
            continue
        loads = params | _sure_locals(P, f, k)
        if kind == 'aug' and (s[0].text == y or s[0].text not in loads):
            continue
        whole = yi == lo and hi == lo + 1
        if rhs_cnt and (y not in params or kind != 'ret' or not whole
                        or any(_nm(x, 'lambda', 'for') for x in rest)):
            continue
        if yi + 1 < len(s) and _op(s[yi + 1], '=', ':='):
            continue
        pre = s[lo:yi]
        if pre:
            calls, mods = _info(P)
            if not _prefix_ok(pre, loads, calls | loads, mods):
                continue
        if any(d <= 0 and _nm(x, 'if', 'for', 'async', 'yield', 'await')
               for _, x, d in _scan(s[yi + 1:hi])):
            continue
        etext = P.src[rest[0].start:rest[-1].end]
        nxt_dot = yi + 1 < len(s) and _op(s[yi + 1], '.')
        bare = ((whole and kind in ('ret', 'asg'))
                or (whole and kind == 'aug' and not _op(rest[0], '*'))
                or (len(rest) == 1 and rest[0].kind in ('NAME', 'STRING'))
                or (len(rest) == 1 and rest[0].kind == 'NUMBER' and not nxt_dot))
        new = etext if bare else '(' + etext + ')'
        return [(ll.start, ll.end, ''), (s[yi].start, s[yi].end, new)]


# ---------------- small removals ----------------

def _try_has_except(P, k):
    # Does the try owning the `finally` at line k have an except clause?
    lls = P.lls
    ind = lls[k].indent
    for j in range(k - 1, -1, -1):
        lj = lls[j]
        if lj.indent < ind:
            return False
        if lj.indent == ind:
            w = lj.toks[0].text
            if w != 'else':
                return w == 'except'
    return False


def _t_pass(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        tx = [x.text for x in ll.toks]
        if tx == ['pass']:
            if _has_sibling(P, k):
                return [(ll.start, ll.end, '')]
        elif tx in (['else', ':', 'pass'], ['finally', ':', 'pass']):
            if tx[0] == 'else' or _try_has_except(P, k):
                return [(ll.start, ll.end, '')]
        elif tx in (['else', ':'], ['finally', ':']) and P.bend[k] == k + 2:
            if ([x.text for x in lls[k + 1].toks] == ['pass']
                    and (tx[0] == 'else' or _try_has_except(P, k))):
                return [(ll.start, lls[k + 1].end, '')]


def _t_retnone(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if (len(t) == 2 and _nm(t[0], 'return') and _nm(t[1], 'None')
                and _def_scope(P, k) is not None):
            return [(t[0].end, t[1].end, '')]
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) != 1 or not _nm(t[0], 'return'):
            continue
        f = _def_scope(P, k)
        if (f is not None and P.bend[f] == k + 1 and f + 1 < len(lls)
                and lls[f + 1].indent == ll.indent and _has_sibling(P, k)):
            return [(ll.start, ll.end, '')]


def _lit_stmt(t):
    # A statement that is just a literal.
    if all(x.kind == 'STRING' for x in t):
        return not any(_is_f(x) for x in t)
    return len(t) == 1 and (_plain_atom(t[0]) or _op(t[0], '...'))


def _t_deadexpr(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or not _lit_stmt(t):
            continue
        f = _def_scope(P, k)
        if f is None or (t[0].kind == 'STRING' and k == f + 1):
            continue
        if _has_sibling(P, k):
            return [(ll.start, ll.end, '')]
        return [(t[0].start, t[-1].end, 'pass')]


def _t_continue(P):
    # A `continue` that is the last line of its loop body does nothing.
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) != 1 or not _nm(t[0], 'continue'):
            continue
        ind = ll.indent
        j = k - 1
        while j >= 0 and lls[j].indent >= ind:
            j -= 1
        if (j >= 0 and _is_header(lls[j]) and _head_word(lls[j]) in ('for', 'while')
                and lls[j + 1].indent == ind and P.bend[j] == k + 1
                and _has_sibling(P, k)):
            return [(ll.start, ll.end, '')]


def _pure(toks, safe, d=0):
    # Can the expression be evaluated without effects or exceptions?
    if not toks or d > 20:
        return False
    if len(toks) == 1:
        x = toks[0]
        if x.kind == 'NAME':
            return x.text in safe or x.text in _CONSTS
        return _plain_atom(x) or _op(x, '...')
    if all(x.kind == 'STRING' for x in toks):
        return not any(_is_f(x) for x in toks)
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
    # `y = <pure expr>` where y is never mentioned again.
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if (len(t) < 3 or ll.indent == 0 or t[0].kind != 'NAME' or t[0].text in _KW
                or not _op(t[1], '=') or not _rhs_ok(t[2:])):
            continue
        f = _def_scope(P, k)
        if f is None:
            continue
        cnt, bad, asn = _func_names(P, f)
        if bad or cnt[t[0].text] != 1:
            continue
        if _pure(t[2:], _safe_names(P, f, k, asn)):
            return [_drop(P, k, k + 1)]


def _simple_params(toks):
    # Parameters whose defaults are plain literals.
    if any(x.kind == 'OP' and x.text in _OPEN for x in toks):
        return False
    parts = _split_top(toks)
    if parts and not parts[-1]:
        parts = parts[:-1]
    for p in parts:
        tx = [x.text for x in p]
        if not (tx in (['*'], ['/'])
                or (len(p) == 2 and tx[0] in ('*', '**') and p[1].kind == 'NAME')
                or (len(p) == 1 and p[0].kind == 'NAME' and tx[0] not in _KW)
                or (len(p) == 3 and p[0].kind == 'NAME' and tx[1] == '='
                    and _plain_atom(p[2]))):
            return False
    return True


def _t_deadfunc(P):
    # A nested def with simple parameters whose name is never used.
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if (ll.indent == 0 or len(t) < 5 or not _is_header(ll) or not _nm(t[0], 'def')
                or t[1].kind != 'NAME' or t[2].text != '(' or t[-2].text != ')'
                or _match(t, 2) != len(t) - 2):
            continue
        if k > 0 and lls[k - 1].toks[0].text == '@':
            continue
        f = _def_scope(P, k)
        if f is None or not _simple_params(list(t[3:-2])):
            continue
        cnt, bad, asn = _func_names(P, f)
        if not bad and cnt[t[1].text] == 1:
            return [_drop(P, k, P.bend[k])]


# ---------------- constant folding ----------------

def _try_fold(toks):
    # _fold_worth is False for an empty token list.
    if _fold_worth(toks):
        ok, v = _ceval(toks)
        if ok:
            return (toks[0].start, toks[-1].end, repr(v))


def _t_cfold(P):
    for ll in P.lls:
        t = ll.toks
        n = len(t)
        if _semi(t):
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
        elif (n > 2 and h.kind == 'NAME' and h.text not in _KW and _asg(t[1])
              and _rhs_ok(t[2:])):
            spans.append((2, n))
        for i, x in enumerate(t):
            if x.kind == 'OP' and x.text in _OPEN:
                j = _match(t, i)
                if j is not None and j > i + 1:
                    spans.append((i + 1, j))
        for a, b in spans:
            e = _try_fold(t[a:b])
            if e is not None:
                return [e]


def _calc(x, op, y):
    # Value of `x op y` for two literals, or None when unsafe to fold.
    xs = isinstance(x, str)
    ys = isinstance(y, str)
    if xs or ys:
        if op == '+' and xs and ys:
            r = x + y
        elif op == '*' and xs != ys:
            s, c = (x, y) if xs else (y, x)
            if not isinstance(c, int) or c < 0 or c > 1000:
                return
            r = s * c
        else:
            return
        return r if len(r) <= 200 else None
    if op in _CMPFN:
        return _CMPFN[op](x, y)
    if op not in _FOLDOPS or (op in ('/', '//', '%') and y == 0):
        return
    if (op == '**' and isinstance(x, int) and isinstance(y, int)
            and (y > 64 or x.bit_length() * y > 64)):
        return
    try:
        r = _BINFN[op](x, y)
    except (ArithmeticError, ValueError, TypeError):
        return
    if isinstance(r, bool):
        return
    if isinstance(r, float):
        return r if math.isfinite(r) else None
    if isinstance(r, int) and abs(r) < _LIM:
        return r


def _prev_ok(p, o):
    # The token before `a o b` must not bind tighter than o.
    if _edge(p, _ARITH_PREV):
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
    # The token after `a o b` must not bind tighter than o.
    if _edge(n, _ARITH_NEXT):
        return True
    if n.kind != 'OP' or n.text == '**':
        return False
    np_ = _BPREC.get(n.text)
    return np_ is not None and np_ <= _BPREC[o]


def _t_fold(P):
    for ll in P.lls:
        t = ll.toks
        nt = len(t)
        for i in range(nt - 2):
            a, o, b = t[i], t[i + 1], t[i + 2]
            op = o.text
            if (o.kind != 'OP' or a.kind not in ('NUMBER', 'STRING')
                    or b.kind not in ('NUMBER', 'STRING')
                    or (op not in _FOLDOPS and op not in _CMPOPS)):
                continue
            x = _lit(a)
            y = _lit(b)
            if x is None or y is None:
                continue
            p = t[i - 1] if i > 0 else None
            n = t[i + 3] if i + 3 < nt else None
            if op in _CMPOPS:
                if (isinstance(x, str) or isinstance(y, str)
                        or not _edge(p, _CMP_PREV) or not _edge(n, _CMP_NEXT)):
                    continue
            elif not _prev_ok(p, op) or not _next_ok(n, op):
                continue
            r = _calc(x, op, y)
            if r is not None:
                return [(a.start, b.end, repr(r))]


# ---------------- extra safe removals ----------------

def _t_assert(P):
    # `assert <truthy constant>[, msg]` never fails and never evaluates msg.
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 2 or not _nm(t[0], 'assert'):
            continue
        if any(_op(x, ';', ':=') for x in t):
            continue
        f = _def_scope(P, k)
        if f is None:
            continue
        parts = _split_top(list(t[1:]))
        if (parts[0] and len(parts) <= 2 and _cond_val(parts[0]) is True
                and _seg_ok(P, f, [k])):
            return [_drop(P, k, k + 1)]


def _t_forempty(P):
    # `for x in ()/[]/{}/'':` with no else clause never runs its body.
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 5 or not _is_header(ll) or not _nm(t[0], 'for'):
            continue
        bk = P.bend[k]
        ii = _for_in(t)
        if bk == k + 1 or ii is None or ii < 2:
            continue
        it = t[ii + 1:-1]
        if len(it) == 2:
            empty = (it[0].kind == 'OP'
                     and [x.text for x in it] in (['(', ')'], ['[', ']'], ['{', '}']))
        else:
            empty = len(it) == 1 and it[0].kind == 'STRING' and _lit(it[0]) == ''
        f = _def_scope(P, k)
        if not empty or f is None:
            continue
        if bk < len(lls) and lls[bk].indent == ll.indent and lls[bk].toks[0].text == 'else':
            continue
        if _seg_ok(P, f, list(range(k, bk))):
            return [_drop(P, k, bk)]


def _t_notnot(P):
    # In an if/elif/while test only truthiness matters: `not not X` -> `X`.
    for ll in P.lls:
        t = ll.toks
        if (len(t) < 5 or not _nm(t[0], 'if', 'elif', 'while')
                or not _nm(t[1], 'not') or not _nm(t[2], 'not')):
            continue
        ci = _cond_split(t)
        if ci is None or ci < 4:
            continue
        if any(depth == 0 and (_op(x, ',', ':=', ';')
                               or _nm(x, 'and', 'or', 'if', 'else', 'lambda', 'for'))
               for _, x, depth in _scan(t[3:ci])):
            continue
        return [(t[1].start, t[3].start, '')]


def _ternary(t):
    # For `return E` / `name = E` where E is one top-level `A if C else B`:
    # (tokens of E, index of `if`, index of `else`).
    if _semi(t):
        return
    if _nm(t[0], 'return'):
        lo = 1
    elif len(t) > 2 and t[0].kind == 'NAME' and t[0].text not in _KW and _op(t[1], '='):
        lo = 2
    else:
        return
    span = list(t[lo:])
    if len(span) < 5 or not _rhs_ok(span):
        return
    ifs = []
    elses = []
    for i, x, depth in _scan(span):
        if depth:
            continue
        if _op(x, ',') or (i == 0 and _op(x, '*', '**')) or _nm(x, 'lambda', 'for', 'async'):
            return
        if _nm(x, 'if'):
            ifs.append(i)
        elif _nm(x, 'else'):
            elses.append(i)
    if len(ifs) == 1 and len(elses) == 1:
        return span, ifs[0], elses[0]


def _t_ternary(P):
    # `return A if <const> else B` / `x = A if <const> else B` -> keep one arm.
    for ll in P.lls:
        tern = _ternary(ll.toks)
        if tern is None:
            continue
        span, a, c = tern
        if not (0 < a < c - 1 and c < len(span) - 1):
            continue
        val = _cond_val(span[a + 1:c])
        if val is None:
            continue
        keep = span[:a] if val else span[c + 1:]
        return [(span[0].start, span[-1].end, P.src[keep[0].start:keep[-1].end])]


# ---------------- boolean simplifications ----------------

def _is_hard(top):
    return any(_nm(x, *_HARD) or _op(x, ':=', ',', ';', ':', '=') for x in top)


def _is_boolexpr(toks, calls, d=0):
    # True when the expression always yields a bool: a comparison, an
    # `in` / `is` test, a `not` expression or a call to a bool builtin.
    if not toks or d > 20:
        return False
    first = toks[0]
    if _op(first, '(') and _match(toks, 0) == len(toks) - 1:
        return _is_boolexpr(toks[1:-1], calls, d + 1)
    top = _top(toks)
    if not top or _is_hard(top) or _op(first, '*', '**'):
        return False
    if _nm(first, 'not'):
        return True
    if any(_op(x, *_CMPOPS) or _nm(x, 'in', 'is') for x in top):
        return True
    return (len(toks) >= 3 and _nm(first, *_BOOLFUNCS) and first.text in calls
            and _op(toks[1], '(') and _match(toks, 1) == len(toks) - 1)


def _neg_text(src, toks):
    text = src[toks[0].start:toks[-1].end]
    if _is_hard(_top(toks)):
        return 'not (' + text + ')'
    return 'not ' + text


def _bconst(x):
    if _nm(x, 'True', 'False'):
        return x.text == 'True'


def _bool_stmt(s):
    # ('return', b) for `return True/False`; (name, b) for `name = True/False`.
    if len(s) == 2 and _nm(s[0], 'return'):
        v = _bconst(s[1])
        if v is not None:
            return ('return', v)
    if len(s) == 3 and s[0].kind == 'NAME' and s[0].text not in _KW and _op(s[1], '='):
        v = _bconst(s[2])
        if v is not None:
            return (s[0].text, v)


def _one_body(P, k):
    # (colon index, body tokens, index after the clause) for a clause whose
    # body is exactly one simple statement.
    lls = P.lls
    t = lls[k].toks
    if _semi(t):
        return
    ci = _cond_split(t)
    if ci is None:
        return
    if ci != len(t) - 1:
        return ci, t[ci + 1:], k + 1
    if P.bend[k] != k + 2:
        return
    bt = lls[k + 1].toks
    if _semi(bt) or _is_header(lls[k + 1]):
        return
    return ci, bt, k + 2


def _safe_test(toks, safe):
    # `[not] a (==|!=|is [not]) b ...` over plain atoms only.
    rest = list(toks)
    if rest and _nm(rest[0], 'not'):
        rest = rest[1:]
    if not rest or not _plain_atom(rest[0], safe):
        return False
    j = 1
    while j < len(rest):
        x = rest[j]
        if _op(x, '==', '!='):
            j += 1
        elif _nm(x, 'is'):
            j += 1
            if j < len(rest) and _nm(rest[j], 'not'):
                j += 1
        else:
            return False
        if j >= len(rest) or not _plain_atom(rest[j], safe):
            return False
        j += 1
    return True


def _t_selfassign(P):
    # `x = x` (or `a, b = a, b`) on names that are surely bound does nothing.
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 3:
            continue
        eqs = [i for i, x in enumerate(t) if _op(x, '=')]
        if len(eqs) != 1:
            continue
        lhs, rhs = t[:eqs[0]], t[eqs[0] + 1:]
        if not lhs or [x.text for x in lhs] != [x.text for x in rhs]:
            continue
        if not all((x.kind == 'NAME' and x.text not in _KW) or _op(x, ',')
                   for x in lhs + rhs):
            continue
        names = [x.text for x in lhs if x.kind == 'NAME']
        f = _def_scope(P, k)
        if not names or f is None:
            continue
        cnt, bad, asn = _func_names(P, f)
        if bad:
            continue
        safe = _safe_names(P, f, k, asn)
        if all(nm in safe for nm in names):
            return [_drop(P, k, k + 1)]


def _t_ifpass(P):
    # `if <name test>: pass` with no elif/else: the test cannot fail or
    # have side effects, so the whole statement does nothing.
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 3 or not _nm(t[0], 'if'):
            continue
        f = _def_scope(P, k)
        if f is None:
            continue
        b = _one_body(P, k)
        if b is None:
            continue
        ci, body, end = b
        if ci < 2 or len(body) != 1 or not _nm(body[0], 'pass'):
            continue
        if (end < len(lls) and lls[end].indent == ll.indent
                and lls[end].toks[0].text in ('elif', 'else')):
            continue
        cnt, bad, asn = _func_names(P, f)
        if not bad and _safe_test(t[1:ci], _safe_names(P, f, k, asn)):
            return [_drop(P, k, end)]


def _t_boolcall(P):
    # `bool(X)` where only truthiness matters -> `X`;
    # `bool(<comparison>)` -> `<comparison>`.
    src = P.src
    for ll in P.lls:
        t = ll.toks
        n = len(t)
        for i in range(n - 3):
            if not _nm(t[i], 'bool') or not _op(t[i + 1], '('):
                continue
            p = t[i - 1] if i > 0 else None
            if p is not None and (_op(p, '.') or _nm(p, 'def', 'class', 'import', 'as')):
                continue
            j = _match(t, i + 1)
            if j is None or j < i + 3:
                continue
            inner = t[i + 2:j]
            top = _top(inner)
            if (any(_op(y, ',', '=', ':', ';') or _nm(y, 'for', 'async', 'yield', 'await')
                    for y in top) or _op(inner[0], '*', '**')):
                continue
            calls = _info(P)[0]
            if 'bool' not in calls:
                return
            nn = t[j + 1] if j + 1 < n else None
            h = t[0]
            truth = ((i == 1 and _nm(h, 'if', 'elif', 'while') and _cond_split(t) == j + 1)
                     or (i == 1 and _nm(h, 'assert') and (nn is None or _op(nn, ',')))
                     or (p is not None and _nm(p, 'not') and _edge(nn, _CMP_NEXT)))
            if not truth and not _is_boolexpr(inner, calls):
                continue
            itext = src[inner[0].start:inner[-1].end]
            if '\n' in src[t[i].start:t[j].end]:
                free = False
            elif len(inner) == 1:
                free = not (inner[0].kind == 'NUMBER' and nn is not None and _op(nn, '.'))
            elif truth:
                free = not _is_hard(top)
            else:
                free = _edge(p, _CMP_PREV) and _edge(nn, _CMP_NEXT)
            return [(t[i].start, t[j].end, itext if free else '(' + itext + ')')]


def _t_ifbool(P):
    # if C: return True / else: return False  ->  return C (or bool(C) / not C)
    lls = P.lls
    src = P.src
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 3 or not _nm(t[0], 'if'):
            continue
        f = _def_scope(P, k)
        if f is None:
            continue
        b1 = _one_body(P, k)
        if b1 is None:
            continue
        ci, s1, nx = b1
        if ci < 2 or nx >= len(lls) or lls[nx].indent != ll.indent or P.scope[nx] != f:
            continue
        nt = lls[nx].toks
        w = nt[0].text
        if w == 'elif':
            continue
        if w == 'else':
            b2 = _one_body(P, nx)
            if b2 is None or b2[0] != 1:
                continue
            _, s2, end = b2
        else:
            if _semi(nt) or _is_header(lls[nx]):
                continue
            s2, end = nt, nx + 1
        st1 = _bool_stmt(s1)
        st2 = _bool_stmt(s2)
        if st1 is None or st2 is None or st1[0] != st2[0] or st1[1] == st2[1]:
            continue
        if w != 'else' and st1[0] != 'return':
            continue
        calls = _info(P)[0]
        cond = t[1:ci]
        ctext = src[cond[0].start:cond[-1].end]
        if not st1[1]:
            expr = _neg_text(src, cond)
        elif _is_boolexpr(cond, calls):
            expr = ctext
        elif 'bool' in calls:
            expr = 'bool(' + ctext + ')'
        else:
            continue
        stmt = ('return ' if st1[0] == 'return' else st1[0] + ' = ') + expr
        endpos = lls[end - 1].end
        nl = '\n' if src[endpos - 1:endpos] == '\n' else ''
        return [(ll.start, endpos, ' ' * ll.indent + stmt + nl)]


def _t_ternbool(P):
    # `True if C else False` -> `C` (C a comparison); `False if C else True` -> `not C`.
    for ll in P.lls:
        tern = _ternary(ll.toks)
        if tern is None:
            continue
        span, a, c = tern
        if a != 1 or c != len(span) - 2 or c < a + 2:
            continue
        lv = _bconst(span[0])
        rv = _bconst(span[-1])
        if lv is None or rv is None or lv == rv:
            continue
        cond = span[a + 1:c]
        if lv:
            if not _is_boolexpr(cond, _info(P)[0]):
                continue
            new = P.src[cond[0].start:cond[-1].end]
        else:
            new = _neg_text(P.src, cond)
        return [(span[0].start, span[-1].end, new)]


def _t_cmpbool(P):
    # `(C) == True` -> `(C)`, `(C) == False` -> `(not C)` when C is a comparison.
    src = P.src
    for ll in P.lls:
        t = ll.toks
        n = len(t)
        if _semi(t):
            continue
        for i in range(n):
            if not _op(t[i], '('):
                continue
            j = _match(t, i)
            if j is None or j < i + 2 or j + 2 >= n:
                continue
            o = t[j + 1]
            q = j + 2
            if _op(o, '==', '!='):
                op = o.text
            elif _nm(o, 'is'):
                op = 'is'
                if _nm(t[q], 'not'):
                    op = 'is not'
                    q += 1
                    if q >= n:
                        continue
            else:
                continue
            val = _bconst(t[q])
            if val is None:
                continue
            nn = t[q + 1] if q + 1 < n else None
            if not _edge(nn, _CMP_NEXT):
                continue
            calls = _info(P)[0]
            p = t[i - 1] if i > 0 else None
            if _edge(p, _CMP_PREV):
                if not _is_boolexpr(t[i + 1:j], calls):
                    continue
                start, inner = i, t[i + 1:j]
            elif _nm(p, *_BOOLFUNCS) and p.text in calls:
                pp = t[i - 2] if i > 1 else None
                if not _edge(pp, _CMP_PREV):
                    continue
                start, inner = i - 1, t[i - 1:j + 1]
            else:
                continue
            if (op in ('==', 'is')) == val:
                new = src[t[start].start:t[j].end]
            else:
                new = '(' + _neg_text(src, inner) + ')'
            return [(t[start].start, t[q].end, new)]


# ---------------- driver ----------------

_TRANSFORMS = (_t_imports, _t_unreach, _t_const, _t_retnone, _t_pass,
               _t_deadexpr, _t_continue, _t_deadstore, _t_deadfunc,
               _t_temp, _t_cfold, _t_fold,
               _t_assert, _t_forempty, _t_notnot, _t_ternary,
               _t_selfassign, _t_ifpass, _t_boolcall, _t_ifbool,
               _t_ternbool, _t_cmpbool)


def _step(src):
    # Apply the first transform that finds something; None when none does.
    P = _parse(src)
    for fn in _TRANSFORMS:
        try:
            edits = fn(P)
        except _Bad:
            edits = None
        if edits:
            return _apply(src, edits)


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
    # cur differs from code only when some step changed the text.
    return cur
```

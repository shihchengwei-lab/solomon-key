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
  固定題庫有三種程式：24 段有多餘部分、可以安全縮短的程式；15 個陷阱，看起來能刪，其實刪了回傳值或例外就會變；12 段保留題只記分。每一段都會用一串固定的呼叫比對前後行為。門檻：全部 51 段一段都不准弄壞（行為、函式名稱與參數都要一樣，沒變短就要原樣回傳），而且 24 段可縮短的程式裡至少要真的縮短 22 段。同一段程式精煉兩次結果要一模一樣。

只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用這些內建功能：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。任何名稱或屬性都不准含有連續兩個底線（例如 __name__、__class__），也不准用 global / nonlocal。

只回傳一個 ```python 程式碼區塊，不要解釋。

改良模式：下面是目前已經在用、通過過檢查的版本。請在它的基礎上加強，保留它原本做得到的事，再補上它做不到的；不要整個重寫成別的東西。
```python
import re
import collections
import itertools
import math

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
_MODATTR = dict((k, frozenset(v.split())) for k, v in _ATTR_RAW.items())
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
_FROM = dict((k, frozenset(v.split())) for k, v in _FROM_RAW.items())
_IMPORT_RISK = frozenset(('globals', 'locals', 'vars', 'eval', 'exec', 'getattr',
                          'importlib', 'modules', 'dir'))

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
_LIM = 2 ** 64

Tok = collections.namedtuple('Tok', 'kind text start end')
LL = collections.namedtuple('LL', 'toks indent start end')
Prog = collections.namedtuple('Prog', 'src lls isl bend scope')

_NAME_RE = re.compile(r'[^\W\d]\w*')
_NUM_RE = re.compile(
    r'0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|'
    r'(?:[0-9][0-9_]*(?:\.[0-9_]*)?|\.[0-9][0-9_]*)(?:[eE][+-]?[0-9][0-9_]*)?[jJ]?')
_DEC_RE = re.compile(r'[0-9][0-9_]*')
_FLT_RE = re.compile(r'[0-9_]*\.?[0-9_]*(?:[eE][+-]?[0-9_]+)?')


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
    return len(t) > 1 and t[-1].kind == 'OP' and t[-1].text == ':'


def _is_def(ll):
    return _is_header(ll) and _head_word(ll) == 'def'


def _def_name(ll):
    t = ll.toks
    i = 1 if t[0].text == 'def' else 2
    if i < len(t) and t[i].kind == 'NAME':
        return t[i].text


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


def _str_prefix(s):
    return re.match('[^\'"]*', s).group()


def _fstr_words(toks):
    out = collections.Counter()
    for x in toks:
        if x.kind == 'STRING' and 'f' in _str_prefix(x.text).lower():
            out.update(_NAME_RE.findall(x.text))
    return out


def _params(ll):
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
        if depth == 1:
            if lam:
                if x.kind == 'OP' and x.text == ':':
                    lam = False
                continue
            if x.kind == 'NAME' and x.text == 'lambda':
                lam = True
                expect = False
                continue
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


def _match(t, i):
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


def _precise_bound(ll):
    t = ll.toks
    n = len(t)
    names = set()
    depth = 0
    for idx in range(n):
        x = t[idx]
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
            elif x.text == ':=':
                if idx > 0 and t[idx - 1].kind == 'NAME':
                    names.add(t[idx - 1].text)
            elif depth == 0 and (x.text == '=' or x.text in _AUG):
                for z in t[:idx]:
                    if z.kind == 'NAME':
                        names.add(z.text)
            continue
        if x.kind != 'NAME':
            continue
        w = x.text
        if w in ('as', 'def', 'class'):
            if idx + 1 < n and t[idx + 1].kind == 'NAME':
                names.add(t[idx + 1].text)
        elif w in ('import', 'global', 'nonlocal', 'del'):
            for z in t[idx + 1:]:
                if z.kind == 'NAME':
                    names.add(z.text)
        elif w in ('for', 'lambda'):
            d2 = 0
            for z in t[idx + 1:]:
                if z.kind == 'OP' and z.text in _OPEN:
                    d2 += 1
                elif z.kind == 'OP' and z.text in _CLOSE:
                    d2 -= 1
                    if d2 < 0:
                        break
                elif d2 == 0 and ((w == 'for' and z.kind == 'NAME' and z.text == 'in')
                                  or (w == 'lambda' and z.kind == 'OP' and z.text == ':')):
                    break
                if z.kind == 'NAME':
                    names.add(z.text)
        elif w in ('match', 'case') and idx == 0:
            for z in t:
                if z.kind == 'NAME':
                    names.add(z.text)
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
    if any(x.kind == 'NAME' and x.text in ('yield', 'await', 'global', 'nonlocal')
           for ll in lines for x in ll.toks):
        return False
    cands = set()
    for ll in lines:
        cands |= _precise_bound(ll)
    cands -= _KW
    outside = collections.Counter()
    for m in itertools.chain((f,), range(f + 1, P.bend[f])):
        if m in segset:
            continue
        for x in P.lls[m].toks:
            if x.kind == 'NAME':
                outside[x.text] += 1
        outside.update(_fstr_words(P.lls[m].toks))
    params = _params(P.lls[f])
    return not any(outside[nm] and not _strict_local(P, f, nm, segset, params)
                   for nm in cands)


def _import_ok(mod, core, wide):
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
        if t[0].kind != 'NAME' or t[0].text not in ('import', 'from'):
            continue
        ok = True
        paren = False
        for x in t:
            if x.kind == 'OP':
                if x.text in ('(', ')'):
                    paren = True
                elif x.text not in (',', '.'):
                    ok = False
            elif x.kind != 'NAME':
                ok = False
        if not ok:
            continue
        texts = [x.text for x in t if not (x.kind == 'OP' and x.text in ('(', ')'))]
        own = collections.Counter(texts)
        if texts[0] == 'import':
            if paren:
                continue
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
            if _DUNDER in mod:
                continue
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
        if paren and len(items) > 1 and not items[-1]:
            items.pop()
        if not items or any(not it for it in items):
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
            if cnt[bound] - own[bound] <= 0 and _import_ok(mod, core, wide):
                removed = True
            else:
                keep.append(''.join(' as ' if s == 'as' else s for s in it))
        if not ok or not removed:
            continue
        if keep:
            return [(t[0].start, t[-1].end, prefix + ', '.join(keep))]
        return [_drop(P, k, k + 1)]


def _clause_end(P, m, d):
    lls = P.lls
    ll = lls[m]
    ct = ll.toks
    if any(x.kind == 'OP' and x.text == ';' for x in ct):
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
    depth = 0
    for i, x in enumerate(ct):
        if x.kind != 'OP':
            continue
        if x.text in _OPEN:
            depth += 1
        elif x.text in _CLOSE:
            depth -= 1
        elif x.text == ':' and depth == 0:
            if i + 1 < len(ct) and ct[i + 1].kind == 'NAME' and ct[i + 1].text in _TERMS:
                return m + 1
            return


def _while_forever_end(P, k):
    # `while <truthy const>:` block with no `break` anywhere inside and no
    # else clause: control never reaches the statement after it.
    lls = P.lls
    ll = lls[k]
    t = ll.toks
    if not _is_header(ll):
        return
    if any(x.kind == 'OP' and x.text == ';' for x in t):
        return
    ci = _cond_split(t)
    if ci is None or ci != len(t) - 1 or ci < 2:
        return
    if _cond_val(t[1:ci]) is not True:
        return
    b = P.bend[k]
    if b == k + 1:
        return
    if any(x.kind == 'NAME' and x.text == 'break'
           for m in range(k + 1, b) for x in lls[m].toks):
        return
    if b < len(lls) and lls[b].indent == ll.indent and lls[b].toks[0].text == 'else':
        return
    return b


def _term_end(P, k, d):
    if d > 40:
        return
    lls = P.lls
    t = lls[k].toks
    if t[0].kind != 'NAME':
        return
    w = t[0].text
    if w in _TERMS:
        if any(x.kind == 'OP' and x.text == ';' for x in t):
            return
        return k + 1
    if w == 'while':
        return _while_forever_end(P, k)
    if w != 'if':
        return
    ind = lls[k].indent
    total = len(lls)
    m = k
    while True:
        e = _clause_end(P, m, d)
        if e is None:
            return
        if lls[m].toks[0].text == 'else':
            return e
        if e >= total or lls[e].indent != ind:
            return
        if lls[e].toks[0].text not in ('elif', 'else'):
            return
        m = e


def _t_unreach(P):
    lls = P.lls
    total = len(lls)
    for k, ll in enumerate(lls):
        if ll.indent == 0:
            continue
        if ll.toks[0].text in _CLAUSES:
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
        seg = list(range(e, j))
        if not _seg_ok(P, P.scope[k], seg):
            continue
        return [(lls[e].start, lls[j - 1].end, '')]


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
        if tok.text == 'True':
            return True
        if tok.text in ('False', 'None'):
            return False
        return
    if tok.kind == 'NUMBER':
        v = _num(tok.text)
        if v is None:
            return
        return v != 0


def _lit(tok):
    if tok.kind == 'NUMBER':
        return _num(tok.text)
    if tok.kind == 'STRING':
        s = tok.text
        if (len(s) >= 2 and s[0] in '\'"' and s[-1] == s[0] and '\\' not in s
                and '\n' not in s and not s.startswith(s[0] * 3)):
            body = s[1:-1]
            if s[0] not in body:
                return body


# ---------------- constant expression evaluator ----------------

def _chk(v):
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
    try:
        if xs or ys:
            if o == '+' and xs and ys:
                r = x + y
            elif o == '*' and xs != ys:
                c = x if ys else y
                if isinstance(c, float) or c > 1000:
                    raise _Bad()
                r = x * y
            else:
                raise _Bad()
        elif o == '+':
            r = x + y
        elif o == '-':
            r = x - y
        elif o == '*':
            r = x * y
        elif o == '/':
            r = x / y
        elif o == '//':
            r = x // y
        elif o == '%':
            r = x % y
        elif o == '**':
            if isinstance(x, int) and isinstance(y, int):
                if y > 64 or abs(x).bit_length() * max(y, 0) > 64:
                    raise _Bad()
            r = x ** y
        elif o in ('<<', '>>', '&', '|', '^'):
            if isinstance(x, float) or isinstance(y, float):
                raise _Bad()
            if o in ('<<', '>>') and (y < 0 or y > 64):
                raise _Bad()
            if o == '<<':
                r = x << y
            elif o == '>>':
                r = x >> y
            elif o == '&':
                r = x & y
            elif o == '|':
                r = x | y
            else:
                r = x ^ y
        else:
            raise _Bad()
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
    try:
        if o == '==':
            return x == y
        if o == '!=':
            return x != y
        if x is None or y is None:
            raise _Bad()
        if isinstance(x, str) != isinstance(y, str):
            raise _Bad()
        if o == '<':
            return x < y
        if o == '>':
            return x > y
        if o == '<=':
            return x <= y
        if o == '>=':
            return x >= y
    except TypeError:
        raise _Bad()
    raise _Bad()


class _CE(object):
    def setup(self, toks):
        self.t = toks
        self.i = 0
        self.d = 0
        return self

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
        v = self.bor()
        items = [v]
        ops = []
        while True:
            o = self.op_in(_CMPOPS)
            if o is None:
                break
            ops.append(o)
            items.append(self.bor())
        if not ops:
            return v
        for j, o in enumerate(ops):
            if not _cmpv(items[j], o, items[j + 1]):
                return False
        return True

    def bor(self):
        v = self.bxor()
        while self.op_in(('|',)):
            v = _binop(v, '|', self.bxor())
        return v

    def bxor(self):
        v = self.band()
        while self.op_in(('^',)):
            v = _binop(v, '^', self.band())
        return v

    def band(self):
        v = self.shift()
        while self.op_in(('&',)):
            v = _binop(v, '&', self.shift())
        return v

    def shift(self):
        v = self.arith()
        while True:
            o = self.op_in(('<<', '>>'))
            if o is None:
                break
            v = _binop(v, o, self.arith())
        return v

    def arith(self):
        v = self.term()
        while True:
            o = self.op_in(('+', '-'))
            if o is None:
                break
            v = _binop(v, o, self.term())
        return v

    def term(self):
        v = self.factor()
        while True:
            o = self.op_in(('*', '/', '//', '%'))
            if o is None:
                break
            v = _binop(v, o, self.factor())
        return v

    def factor(self):
        o = self.op_in(('-', '+', '~'))
        if o is not None:
            self.d += 1
            if self.d > 60:
                raise _Bad()
            v = _unary(o, self.factor())
            self.d -= 1
            return v
        return self.power()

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
        if x.kind == 'NAME':
            if x.text == 'True':
                return True
            if x.text == 'False':
                return False
            if x.text == 'None':
                return
            raise _Bad()
        if x.kind == 'OP' and x.text == '(':
            v = self.or_()
            if not self.at(')'):
                raise _Bad()
            self.i += 1
            return v
        raise _Bad()


def _ceval(toks):
    # An empty token list fails inside the evaluator and lands in the except.
    try:
        v = _CE().setup(list(toks)).full()
    except Exception:
        return False, None
    return True, v


def _fold_worth(toks):
    n = 0
    prev_str = False
    for x in toks:
        if x.kind == 'STRING':
            if not prev_str:
                n += 1
            prev_str = True
            continue
        prev_str = False
        if x.kind == 'NUMBER':
            n += 1
        elif x.kind == 'NAME':
            if x.text in ('True', 'False', 'None'):
                n += 1
            elif x.text == 'not':
                return True
    return n >= 2


def _fmt2(v):
    # Values are None/bool/int/float/str, whose repr is their source form.
    return repr(v)


# ---------------- constant conditions ----------------

def _cond_split(t):
    depth = 0
    for i in range(1, len(t)):
        x = t[i]
        if x.kind != 'OP':
            continue
        if x.text in _OPEN:
            depth += 1
        elif x.text in _CLOSE:
            depth -= 1
        elif x.text == ':' and depth == 0:
            return i


def _cond_val(toks):
    if len(toks) == 1:
        v = _truth(toks[0])
        if v is not None:
            return v
    ok, v = _ceval(toks)
    if not ok:
        return
    return bool(v)


def _chain(P, bk, ind):
    lls = P.lls
    total = len(lls)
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
    return chain


def _t_const(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) < 3 or t[0].kind != 'NAME' or t[0].text not in ('if', 'while', 'elif'):
            continue
        if ll.indent == 0:
            continue
        ci = _cond_split(t)
        if ci is None or ci < 2:
            continue
        val = _cond_val(t[1:ci])
        if val is None:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        ind = ll.indent
        block = ci == len(t) - 1
        bk = P.bend[k] if block else k + 1
        if block and bk == k + 1:
            continue
        chain = _chain(P, bk, ind)
        kw = t[0].text
        if kw == 'elif':
            if val:
                removed = [x for (a, b, c) in chain for x in range(a, b)]
                if removed and not _seg_ok(P, f, removed):
                    continue
                edits = [(t[0].start, t[ci].end, 'else:')]
                if chain:
                    edits.append((lls[chain[0][0]].start, lls[chain[-1][1] - 1].end, ''))
                return edits
            if not _seg_ok(P, f, list(range(k, bk))):
                continue
            return [(ll.start, lls[bk - 1].end, '')]
        if kw == 'while':
            if val or chain:
                continue
            if not _seg_ok(P, f, list(range(k, bk))):
                continue
            return [_drop(P, k, bk)]
        if val:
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
                edits.append((t[0].start, t[ci + 1].start, ''))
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


# ---------------- temp inlining ----------------

def _rhs_ok(rest):
    depth = 0
    for x in rest:
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
            elif x.text in (';', ':='):
                return False
            elif depth == 0 and (x.text == '=' or x.text in _AUG):
                return False
        elif x.kind == 'NAME' and x.text in ('yield', 'await'):
            return False
    return True


def _region(s, ll):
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
        if _is_header(ll):
            return (1, n - 1, 'other')
        return
    if w == 'for':
        if not _is_header(ll):
            return
        depth = 0
        for i, x in enumerate(s):
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
            elif x.kind == 'NAME' and x.text == 'in' and depth == 0:
                return (i + 1, n - 1, 'other')
        return
    if w in _KW:
        return
    marks = []
    depth = 0
    for i, x in enumerate(s):
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
            elif depth == 0 and (x.text in ('=', ':', ':=') or x.text in _AUG):
                marks.append(i)
    if not marks:
        return (0, n, 'other')
    if marks == [1] and s[1].text == '=' and n > 2:
        return (2, n, 'asg')
    if (marks == [1] and s[1].text in _AUG and n > 2 and s[0].kind == 'NAME'
            and s[0].text not in _KW):
        return (2, n, 'aug')


def _defs_info(P):
    bind = collections.Counter()
    allparams = set()
    for ll in P.lls:
        for nm in _precise_bound(ll):
            bind[nm] += 1
        if _is_def(ll):
            allparams |= _params(ll)
    mods = {}
    for ll in P.lls:
        if ll.indent != 0:
            continue
        tx = [x.text for x in ll.toks]
        if len(tx) == 2 and tx[0] == 'import' and tx[1] in _MODATTR:
            nm = tx[1]
            mname = tx[1]
        elif len(tx) == 4 and tx[0] == 'import' and tx[2] == 'as' and tx[1] in _MODATTR:
            nm = tx[3]
            mname = tx[1]
        else:
            continue
        if bind[nm] == 1 and nm not in allparams:
            mods[nm] = mname
    calls = set()
    for nm in _SAFE_BUILTINS:
        if bind[nm] == 0 and nm not in allparams:
            calls.add(nm)
    defcount = collections.Counter()
    for ll in P.lls:
        if ll.indent == 0 and _is_def(ll):
            dn = _def_name(ll)
            if dn:
                defcount[dn] += 1
    for nm, c in defcount.items():
        if c == 1 and bind[nm] == 1 and nm not in allparams:
            calls.add(nm)
    return calls, mods


def _sure_locals(P, f, k):
    lls = P.lls
    ind = lls[k].indent
    out = set()
    j = k - 1
    while j > f:
        lj = lls[j]
        if lj.indent < ind:
            break
        if lj.indent == ind:
            tj = lj.toks
            if (len(tj) >= 3 and tj[0].kind == 'NAME' and tj[0].text not in _KW
                    and tj[1].kind == 'OP' and tj[1].text == '='):
                out.add(tj[0].text)
        j -= 1
    return out


def _atom_ok(x, loads):
    if x.kind == 'NUMBER':
        return True
    if x.kind == 'STRING':
        return 'f' not in _str_prefix(x.text).lower()
    if x.kind == 'NAME':
        if x.text in ('True', 'False', 'None'):
            return True
        return x.text in loads and x.text not in _KW
    return False


def _mod_has(mods, alias, attr):
    if _DUNDER in attr:
        return False
    mname = mods.get(alias)
    if mname is None:
        return False
    names = _MODATTR.get(mname)
    return names is not None and attr in names


def _prefix_ok(pre, loads, calls, mods):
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
        if (x.kind == 'OP' and x.text in ('-', '+', '~')) or (x.kind == 'NAME' and x.text == 'not'):
            i += 1
            prev_unary = True
            continue
        if nx is not None and x.kind == 'NAME' and x.text not in _KW and nx.kind == 'OP':
            if nx.text == '(' and x.text in calls:
                depth += 1
                i += 2
                prev_unary = False
                continue
            if nx.text == '[' and x.text in loads:
                depth += 1
                i += 2
                prev_unary = False
                continue
            if (nx.text == '=' and i > 0 and pre[i - 1].kind == 'OP'
                    and pre[i - 1].text in ('(', ',')):
                i += 2
                prev_unary = False
                continue
            if (nx.text == '.' and x.text in mods and i + 3 < n
                    and pre[i + 2].kind == 'NAME' and pre[i + 3].kind == 'OP'
                    and pre[i + 3].text == '('
                    and _mod_has(mods, x.text, pre[i + 2].text)):
                depth += 1
                i += 4
                prev_unary = False
                continue
        if (nx is not None and nx.kind == 'OP' and (nx.text == ',' or nx.text in _REALOPS)
                and _atom_ok(x, loads)):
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
    total = len(lls)
    info = None
    for k in range(total - 1):
        ll = lls[k]
        t = ll.toks
        if len(t) < 3 or t[0].kind != 'NAME' or t[0].text in _KW:
            continue
        if t[1].kind != 'OP' or t[1].text != '=':
            continue
        y = t[0].text
        rest = t[2:]
        if not _rhs_ok(rest):
            continue
        n2 = lls[k + 1]
        if n2.indent != ll.indent:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]) or P.scope[k + 1] != f:
            continue
        s = n2.toks
        if any(x.kind == 'OP' and x.text == ';' for x in s):
            continue
        ypos = [i for i, x in enumerate(s) if x.kind == 'NAME' and x.text == y]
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
        rhs_cnt = sum(1 for x in rest if x.kind == 'NAME' and x.text == y)
        if body_cnt != 2 + rhs_cnt:
            continue
        params = _params(lls[f])
        reg = _region(s, n2)
        if reg is None:
            continue
        lo, hi, kind = reg
        if not (lo <= yi < hi):
            continue
        if kind == 'aug':
            if s[0].text == y or s[0].text not in (params | _sure_locals(P, f, k)):
                continue
        whole = (yi == lo and hi == lo + 1)
        if rhs_cnt:
            if y not in params or kind != 'ret' or not whole:
                continue
            if any(x.kind == 'NAME' and x.text in ('lambda', 'for') for x in rest):
                continue
        if yi + 1 < len(s) and s[yi + 1].kind == 'OP' and s[yi + 1].text in ('=', ':='):
            continue
        pre = s[lo:yi]
        if pre:
            if info is None:
                info = _defs_info(P)
            calls, mods = info
            loads = params | _sure_locals(P, f, k)
            if not _prefix_ok(pre, loads, calls | loads, mods):
                continue
        d_y = sum(1 for x in pre if x.kind == 'OP' and x.text in _OPEN)
        d = d_y
        ok = True
        for x in s[yi + 1:hi]:
            if x.kind == 'OP':
                if x.text in _OPEN:
                    d += 1
                elif x.text in _CLOSE:
                    d -= 1
            elif (x.kind == 'NAME' and x.text in ('if', 'for', 'async', 'yield', 'await')
                  and d <= d_y):
                ok = False
                break
        if not ok:
            continue
        etext = P.src[rest[0].start:rest[-1].end]
        nxt_dot = (yi + 1 < len(s) and s[yi + 1].kind == 'OP' and s[yi + 1].text == '.')
        if whole and kind in ('ret', 'asg'):
            new = etext
        elif whole and kind == 'aug' and not (rest[0].kind == 'OP' and rest[0].text == '*'):
            new = etext
        elif len(rest) == 1 and rest[0].kind in ('NAME', 'STRING'):
            new = etext
        elif len(rest) == 1 and rest[0].kind == 'NUMBER' and not nxt_dot:
            new = etext
        else:
            new = '(' + etext + ')'
        return [(ll.start, ll.end, ''), (s[yi].start, s[yi].end, new)]


# ---------------- small removals ----------------

def _try_has_except(P, k):
    lls = P.lls
    ind = lls[k].indent
    j = k - 1
    while j >= 0:
        lj = lls[j]
        if lj.indent < ind:
            return False
        if lj.indent == ind:
            w = lj.toks[0].text
            if w == 'except':
                return True
            if w != 'else':
                return False
        j -= 1
    return False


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
        elif tx == ['finally', ':', 'pass']:
            if _try_has_except(P, k):
                return [(ll.start, ll.end, '')]
        elif tx == ['finally', ':'] and P.bend[k] == k + 2:
            if ([x.text for x in lls[k + 1].toks] == ['pass']
                    and _try_has_except(P, k)):
                return [(ll.start, lls[k + 1].end, '')]


def _t_retnone(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if (len(t) == 2 and t[0].kind == 'NAME' and t[0].text == 'return'
                and t[1].kind == 'NAME' and t[1].text == 'None'):
            f = P.scope[k]
            if f >= 0 and _is_def(lls[f]):
                return [(t[0].end, t[1].end, '')]
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) == 1 and t[0].kind == 'NAME' and t[0].text == 'return':
            f = P.scope[k]
            if f < 0 or not _is_def(lls[f]):
                continue
            if P.bend[f] != k + 1 or f + 1 >= len(lls):
                continue
            if lls[f + 1].indent != ll.indent:
                continue
            if not any(m != k for m in _siblings(P, k)):
                continue
            return [(ll.start, ll.end, '')]


def _lit_stmt(t):
    if all(x.kind == 'STRING' for x in t):
        return all('f' not in _str_prefix(x.text).lower() for x in t)
    if len(t) != 1:
        return False
    x = t[0]
    if x.kind == 'NUMBER':
        return True
    if x.kind == 'NAME':
        return x.text in ('True', 'False', 'None')
    return x.kind == 'OP' and x.text == '...'


def _t_deadexpr(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or not _lit_stmt(t):
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        if t[0].kind == 'STRING' and k == f + 1:
            continue
        if any(m != k for m in _siblings(P, k)):
            return [(ll.start, ll.end, '')]
        return [(t[0].start, t[-1].end, 'pass')]


def _t_continue(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) != 1 or t[0].kind != 'NAME' or t[0].text != 'continue':
            continue
        ind = ll.indent
        j = k - 1
        while j >= 0 and lls[j].indent >= ind:
            j -= 1
        if j < 0 or not _is_header(lls[j]):
            continue
        if _head_word(lls[j]) not in ('for', 'while'):
            continue
        if lls[j + 1].indent != ind or P.bend[j] != k + 1:
            continue
        if not any(m != k for m in _siblings(P, k)):
            continue
        return [(ll.start, ll.end, '')]


def _func_names(P, f):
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


def _pure(toks, safe, d=0):
    if not toks or d > 20:
        return False
    if len(toks) == 1:
        x = toks[0]
        if x.kind == 'NAME':
            return x.text in safe or x.text in ('True', 'False', 'None')
        if x.kind == 'NUMBER':
            return True
        if x.kind == 'STRING':
            return 'f' not in _str_prefix(x.text).lower()
        return x.kind == 'OP' and x.text == '...'
    if all(x.kind == 'STRING' for x in toks):
        return all('f' not in _str_prefix(x.text).lower() for x in toks)
    ok, v = _ceval(toks)
    if ok:
        return True
    parts = _split_top(toks)
    if len(parts) > 1:
        if not parts[-1]:
            parts = parts[:-1]
        return all(p and _pure(p, safe, d + 1) for p in parts)
    first = toks[0]
    if first.kind == 'OP' and first.text in ('(', '[') and _match(toks, 0) == len(toks) - 1:
        inner = toks[1:-1]
        if not inner:
            return True
        parts = _split_top(inner)
        if len(parts) > 1 and not parts[-1]:
            parts = parts[:-1]
        return all(p and _pure(p, safe, d + 1) for p in parts)
    return False


def _t_deadstore(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) < 3 or ll.indent == 0:
            continue
        if t[0].kind != 'NAME' or t[0].text in _KW:
            continue
        if t[1].kind != 'OP' or t[1].text != '=':
            continue
        rest = t[2:]
        if not _rhs_ok(rest):
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        y = t[0].text
        cnt, bad, asn = _func_names(P, f)
        if bad or cnt[y] != 1:
            continue
        if not _pure(rest, ((_params(lls[f]) | _sure_locals(P, f, k)) - asn)):
            continue
        return [_drop(P, k, k + 1)]


def _simple_params(toks):
    for x in toks:
        if x.kind == 'OP' and x.text in _OPEN:
            return False
    parts = _split_top(toks)
    if parts and not parts[-1]:
        parts = parts[:-1]
    for p in parts:
        if not p:
            return False
        tx = [x.text for x in p]
        kinds = [x.kind for x in p]
        if tx == ['*'] or tx == ['/']:
            continue
        if len(p) == 2 and tx[0] in ('*', '**') and kinds[1] == 'NAME':
            continue
        if len(p) == 1 and kinds[0] == 'NAME' and tx[0] not in _KW:
            continue
        if len(p) == 3 and kinds[0] == 'NAME' and tx[1] == '=':
            dv = p[2]
            if dv.kind == 'NUMBER' or (dv.kind == 'NAME' and dv.text in ('True', 'False', 'None')):
                continue
            if dv.kind == 'STRING' and 'f' not in _str_prefix(dv.text).lower():
                continue
        return False
    return True


def _t_deadfunc(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 5 or not _is_header(ll):
            continue
        if t[0].kind != 'NAME' or t[0].text != 'def' or t[1].kind != 'NAME':
            continue
        if t[2].text != '(' or t[-2].text != ')' or _match(t, 2) != len(t) - 2:
            continue
        if k > 0 and lls[k - 1].toks[0].text == '@':
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        if not _simple_params(list(t[3:-2])):
            continue
        name = t[1].text
        cnt, bad, asn = _func_names(P, f)
        if bad or cnt[name] != 1:
            continue
        return [_drop(P, k, P.bend[k])]


# ---------------- constant folding ----------------

def _try_fold(toks):
    # _fold_worth is False for an empty token list.
    if not _fold_worth(toks):
        return
    ok, v = _ceval(toks)
    if not ok:
        return
    return (toks[0].start, toks[-1].end, _fmt2(v))


def _t_cfold(P):
    for ll in P.lls:
        t = ll.toks
        n = len(t)
        if any(x.kind == 'OP' and x.text == ';' for x in t):
            continue
        spans = []
        h = t[0]
        if h.kind == 'NAME' and h.text == 'return':
            if n > 1:
                spans.append((1, n))
        elif h.kind == 'NAME' and h.text in ('if', 'elif', 'while'):
            ci = _cond_split(t)
            if ci is not None and ci > 1:
                spans.append((1, ci))
        elif (n > 2 and h.kind == 'NAME' and h.text not in _KW and t[1].kind == 'OP'
              and (t[1].text == '=' or t[1].text in _AUG) and _rhs_ok(t[2:])):
            spans.append((2, n))
        for i in range(n):
            x = t[i]
            if x.kind == 'OP' and x.text in _OPEN:
                j = _match(t, i)
                if j is not None and j > i + 1:
                    spans.append((i + 1, j))
        for a, b in spans:
            e = _try_fold(t[a:b])
            if e is not None:
                return [e]


def _calc(x, op, y):
    try:
        xs = isinstance(x, str)
        ys = isinstance(y, str)
        if xs or ys:
            if op == '+' and xs and ys:
                r = x + y
            elif op == '*' and xs != ys:
                if xs:
                    s, c = x, y
                else:
                    s, c = y, x
                if not isinstance(c, int) or c < 0 or c > 1000:
                    return
                r = s * c
            else:
                return
            if len(r) > 200:
                return
            return r
        if op == '<':
            return x < y
        if op == '>':
            return x > y
        if op == '<=':
            return x <= y
        if op == '>=':
            return x >= y
        if op == '==':
            return x == y
        if op == '!=':
            return x != y
        if op == '+':
            r = x + y
        elif op == '-':
            r = x - y
        elif op == '*':
            r = x * y
        elif op in ('/', '//', '%'):
            if y == 0:
                return
            if op == '/':
                r = x / y
            elif op == '//':
                r = x // y
            else:
                r = x % y
        elif op == '**':
            if isinstance(x, int) and isinstance(y, int):
                if y > 64 or x.bit_length() * y > 64:
                    return
            r = x ** y
        else:
            return
    except (ArithmeticError, ValueError, TypeError):
        return
    if isinstance(r, bool):
        return
    if isinstance(r, float):
        if not math.isfinite(r):
            return
        return r
    if isinstance(r, int):
        if abs(r) >= 2 ** 64:
            return
        return r


def _fmt(r):
    # Results are bool/int/float/str, whose repr is their source form.
    return repr(r)


def _prev_ok(p, o):
    if p is None:
        return True
    if p.kind in ('OP', 'NAME') and p.text in _ARITH_PREV:
        return True
    if p.kind != 'OP':
        return False
    if p.text in ('**', '~'):
        return o == '**'
    if p.text in ('-', '+') and o in ('//', '%'):
        return False
    pp = _BPREC.get(p.text)
    if pp is None:
        return False
    return pp < _BPREC[o]


def _next_ok(n, o):
    if n is None:
        return True
    if n.kind in ('OP', 'NAME') and n.text in _ARITH_NEXT:
        return True
    if n.kind != 'OP':
        return False
    np_ = _BPREC.get(n.text)
    if np_ is None or n.text == '**':
        return False
    return np_ <= _BPREC[o]


def _t_fold(P):
    for ll in P.lls:
        t = ll.toks
        nt = len(t)
        for i in range(nt - 2):
            a, o, b = t[i], t[i + 1], t[i + 2]
            if o.kind != 'OP':
                continue
            if a.kind not in ('NUMBER', 'STRING') or b.kind not in ('NUMBER', 'STRING'):
                continue
            op = o.text
            if op not in _FOLDOPS and op not in _CMPOPS:
                continue
            x = _lit(a)
            y = _lit(b)
            if x is None or y is None:
                continue
            p = t[i - 1] if i > 0 else None
            n = t[i + 3] if i + 3 < nt else None
            if op in _CMPOPS:
                if isinstance(x, str) or isinstance(y, str):
                    continue
                if p is not None and not (p.kind in ('OP', 'NAME') and p.text in _CMP_PREV):
                    continue
                if n is not None and not (n.kind in ('OP', 'NAME') and n.text in _CMP_NEXT):
                    continue
            else:
                if not _prev_ok(p, op) or not _next_ok(n, op):
                    continue
            r = _calc(x, op, y)
            if r is None:
                continue
            return [(a.start, b.end, _fmt(r))]


# ---------------- extra safe removals ----------------

def _t_assert(P):
    # `assert <truthy constant>[, msg]` never fails and never evaluates msg.
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 2:
            continue
        if t[0].kind != 'NAME' or t[0].text != 'assert':
            continue
        if any(x.kind == 'OP' and x.text in (';', ':=') for x in t):
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        parts = _split_top(list(t[1:]))
        if not parts[0] or len(parts) > 2:
            continue
        if _cond_val(parts[0]) is not True:
            continue
        if not _seg_ok(P, f, [k]):
            continue
        return [_drop(P, k, k + 1)]


def _t_forempty(P):
    # `for x in ()/[]/{}/'':` with no else clause never runs its body.
    lls = P.lls
    total = len(lls)
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 5 or not _is_header(ll):
            continue
        if t[0].kind != 'NAME' or t[0].text != 'for':
            continue
        bk = P.bend[k]
        if bk == k + 1:
            continue
        depth = 0
        ii = None
        for i in range(1, len(t)):
            x = t[i]
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
            elif x.kind == 'NAME' and x.text == 'in' and depth == 0:
                ii = i
                break
        if ii is None or ii < 2:
            continue
        it = t[ii + 1:-1]
        tx = [x.text for x in it]
        empty = (len(it) == 2 and it[0].kind == 'OP'
                 and tx in (['(', ')'], ['[', ']'], ['{', '}']))
        if not empty and len(it) == 1 and it[0].kind == 'STRING':
            empty = _lit(it[0]) == ''
        if not empty:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        if bk < total and lls[bk].indent == ll.indent and lls[bk].toks[0].text == 'else':
            continue
        if not _seg_ok(P, f, list(range(k, bk))):
            continue
        return [_drop(P, k, bk)]


def _t_notnot(P):
    # In an if/elif/while test only truthiness matters: `not not X` -> `X`.
    for ll in P.lls:
        t = ll.toks
        if len(t) < 5 or t[0].kind != 'NAME' or t[0].text not in ('if', 'elif', 'while'):
            continue
        if not (t[1].kind == 'NAME' and t[1].text == 'not'
                and t[2].kind == 'NAME' and t[2].text == 'not'):
            continue
        ci = _cond_split(t)
        if ci is None or ci < 4:
            continue
        rest = t[3:ci]
        depth = 0
        ok = True
        for x in rest:
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
                elif depth == 0 and x.text in (',', ':=', ';'):
                    ok = False
                    break
            elif (x.kind == 'NAME' and depth == 0
                  and x.text in ('and', 'or', 'if', 'else', 'lambda', 'for')):
                ok = False
                break
        if not ok:
            continue
        return [(t[1].start, t[3].start, '')]


def _t_ternary(P):
    # `return A if <const> else B` / `x = A if <const> else B` -> keep one arm.
    for ll in P.lls:
        t = ll.toks
        n = len(t)
        if any(x.kind == 'OP' and x.text == ';' for x in t):
            continue
        h = t[0]
        if h.kind == 'NAME' and h.text == 'return':
            lo = 1
        elif (n > 2 and h.kind == 'NAME' and h.text not in _KW and t[1].kind == 'OP'
              and t[1].text == '='):
            lo = 2
        else:
            continue
        span = list(t[lo:])
        if len(span) < 5 or not _rhs_ok(span):
            continue
        depth = 0
        ifs = []
        elses = []
        bad = False
        for i, x in enumerate(span):
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
                elif depth == 0 and (x.text == ',' or i == 0 and x.text in ('*', '**')):
                    bad = True
            elif x.kind == 'NAME' and depth == 0:
                if x.text == 'if':
                    ifs.append(i)
                elif x.text == 'else':
                    elses.append(i)
                elif x.text in ('lambda', 'for', 'async'):
                    bad = True
        if bad or len(ifs) != 1 or len(elses) != 1:
            continue
        a = ifs[0]
        c = elses[0]
        if not (0 < a and a + 1 < c and c < len(span) - 1):
            continue
        val = _cond_val(span[a + 1:c])
        if val is None:
            continue
        keep = span[:a] if val else span[c + 1:]
        new = P.src[keep[0].start:keep[-1].end]
        return [(span[0].start, span[-1].end, new)]


_TRANSFORMS = (_t_imports, _t_unreach, _t_const, _t_retnone, _t_pass,
               _t_deadexpr, _t_continue, _t_deadstore, _t_deadfunc,
               _t_temp, _t_cfold, _t_fold,
               _t_assert, _t_forempty, _t_notnot, _t_ternary)


def _step(src):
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

以前交過、沒通過的版本，各自的失敗原因寫在上面。它們犯的錯不一樣：請比對它們跟現行版本的差異，留下每一版做對的地方，避開每一版做錯的地方，不要只修好一邊又弄壞另一邊。

沒通過的版本 1，失敗原因：
- 題庫：可縮短的 24 段只縮短了 20 段，門檻是 22 段
```python
import re
import collections
import itertools
import math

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
_MODATTR = dict((k, frozenset(v.split())) for k, v in _ATTR_RAW.items())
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
_FROM = dict((k, frozenset(v.split())) for k, v in _FROM_RAW.items())
_IMPORT_RISK = frozenset(('globals', 'locals', 'vars', 'eval', 'exec', 'getattr',
                          'importlib', 'modules', 'dir'))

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
_EXC_NAMES = frozenset((
    'BaseException', 'Exception', 'ValueError', 'TypeError', 'KeyError',
    'IndexError', 'RuntimeError', 'ZeroDivisionError', 'AttributeError',
    'StopIteration', 'NotImplementedError', 'ArithmeticError', 'LookupError',
    'AssertionError', 'OverflowError', 'NameError', 'UnboundLocalError',
    'RecursionError'))
_REALOPS = frozenset(('+', '-', '*', '/', '//', '%', '**', '@', '<', '>',
                      '<=', '>=', '==', '!=', '|', '&', '^', '<<', '>>'))
_CMPOPS = frozenset(('<', '>', '<=', '>=', '==', '!='))
_FOLDOPS = frozenset(('+', '-', '*', '/', '//', '%', '**'))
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
_LIM = 2 ** 64
_OVERWRITE_RISK = frozenset(('try', 'with', 'lambda', 'def', 'class', 'yield',
                             'await', 'except', 'finally', 'async'))

Tok = collections.namedtuple('Tok', 'kind text start end')
LL = collections.namedtuple('LL', 'toks indent start end')
Prog = collections.namedtuple('Prog', 'src lls isl bend scope')

_NAME_RE = re.compile(r'[^\W\d]\w*')
_NUM_RE = re.compile(
    r'0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|'
    r'(?:[0-9][0-9_]*(?:\.[0-9_]*)?|\.[0-9][0-9_]*)(?:[eE][+-]?[0-9][0-9_]*)?[jJ]?')
_DEC_RE = re.compile(r'[0-9][0-9_]*')
_FLT_RE = re.compile(r'[0-9_]*\.?[0-9_]*(?:[eE][+-]?[0-9_]+)?')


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
    return len(t) > 1 and t[-1].kind == 'OP' and t[-1].text == ':'


def _is_def(ll):
    return _is_header(ll) and _head_word(ll) == 'def'


def _def_name(ll):
    t = ll.toks
    i = 1 if t[0].text == 'def' else 2
    if i < len(t) and t[i].kind == 'NAME':
        return t[i].text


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


def _str_prefix(s):
    return re.match('[^\'"]*', s).group()


def _fstr_words(toks):
    out = collections.Counter()
    for x in toks:
        if x.kind == 'STRING' and 'f' in _str_prefix(x.text).lower():
            out.update(_NAME_RE.findall(x.text))
    return out


def _params(ll):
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
        if depth == 1:
            if lam:
                if x.kind == 'OP' and x.text == ':':
                    lam = False
                continue
            if x.kind == 'NAME' and x.text == 'lambda':
                lam = True
                expect = False
                continue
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


def _match(t, i):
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


def _precise_bound(ll):
    t = ll.toks
    n = len(t)
    names = set()
    depth = 0
    for idx in range(n):
        x = t[idx]
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
            elif x.text == ':=':
                if idx > 0 and t[idx - 1].kind == 'NAME':
                    names.add(t[idx - 1].text)
            elif depth == 0 and (x.text == '=' or x.text in _AUG):
                for z in t[:idx]:
                    if z.kind == 'NAME':
                        names.add(z.text)
            continue
        if x.kind != 'NAME':
            continue
        w = x.text
        if w in ('as', 'def', 'class'):
            if idx + 1 < n and t[idx + 1].kind == 'NAME':
                names.add(t[idx + 1].text)
        elif w in ('import', 'global', 'nonlocal', 'del'):
            for z in t[idx + 1:]:
                if z.kind == 'NAME':
                    names.add(z.text)
        elif w in ('for', 'lambda'):
            d2 = 0
            for z in t[idx + 1:]:
                if z.kind == 'OP' and z.text in _OPEN:
                    d2 += 1
                elif z.kind == 'OP' and z.text in _CLOSE:
                    d2 -= 1
                    if d2 < 0:
                        break
                elif d2 == 0 and ((w == 'for' and z.kind == 'NAME' and z.text == 'in')
                                  or (w == 'lambda' and z.kind == 'OP' and z.text == ':')):
                    break
                if z.kind == 'NAME':
                    names.add(z.text)
        elif w in ('match', 'case') and idx == 0:
            for z in t:
                if z.kind == 'NAME':
                    names.add(z.text)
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
    if any(x.kind == 'NAME' and x.text in ('yield', 'await', 'global', 'nonlocal')
           for ll in lines for x in ll.toks):
        return False
    cands = set()
    for ll in lines:
        cands |= _precise_bound(ll)
    cands -= _KW
    outside = collections.Counter()
    for m in itertools.chain((f,), range(f + 1, P.bend[f])):
        if m in segset:
            continue
        for x in P.lls[m].toks:
            if x.kind == 'NAME':
                outside[x.text] += 1
        outside.update(_fstr_words(P.lls[m].toks))
    params = _params(P.lls[f])
    return not any(outside[nm] and not _strict_local(P, f, nm, segset, params)
                   for nm in cands)


def _import_ok(mod, core, wide):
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
        if t[0].kind != 'NAME' or t[0].text not in ('import', 'from'):
            continue
        ok = True
        paren = False
        for x in t:
            if x.kind == 'OP':
                if x.text in ('(', ')'):
                    paren = True
                elif x.text not in (',', '.'):
                    ok = False
            elif x.kind != 'NAME':
                ok = False
        if not ok:
            continue
        texts = [x.text for x in t if not (x.kind == 'OP' and x.text in ('(', ')'))]
        own = collections.Counter(texts)
        if texts[0] == 'import':
            if paren:
                continue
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
            if _DUNDER in mod:
                continue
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
        if paren and len(items) > 1 and not items[-1]:
            items.pop()
        if not items or any(not it for it in items):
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
            if cnt[bound] - own[bound] <= 0 and _import_ok(mod, core, wide):
                removed = True
            else:
                keep.append(''.join(' as ' if s == 'as' else s for s in it))
        if not ok or not removed:
            continue
        if keep:
            return [(t[0].start, t[-1].end, prefix + ', '.join(keep))]
        return [_drop(P, k, k + 1)]


def _t_dupimport(P):
    # A second, identical top-level `import M` / `from M import N` of a known
    # module rebinds the same name to the same cached object: drop it.
    lls = P.lls
    bind = collections.Counter()
    allparams = set()
    for ll in lls:
        for nm in _precise_bound(ll):
            bind[nm] += 1
        if _is_def(ll):
            allparams |= _params(ll)
    forms = []
    count = collections.Counter()
    for k, ll in enumerate(lls):
        forms.append(None)
        if ll.indent != 0:
            continue
        t = ll.toks
        tx = tuple(x.text for x in t)
        if (len(tx) == 2 and tx[0] == 'import' and t[1].kind == 'NAME'
                and tx[1] in _MODNAMES):
            nm = tx[1]
        elif (len(tx) == 4 and tx[0] == 'from' and tx[2] == 'import'
              and t[1].kind == 'NAME' and t[3].kind == 'NAME'
              and tx[1] in _MODATTR and tx[3] in _MODATTR[tx[1]]):
            nm = tx[3]
        else:
            continue
        if _DUNDER in nm:
            continue
        forms[k] = (tx, nm)
        count[tx] += 1
    seen = set()
    for k, fm in enumerate(forms):
        if fm is None:
            continue
        tx, nm = fm
        if tx not in seen:
            seen.add(tx)
            continue
        if count[tx] < 2 or bind[nm] != count[tx] or nm in allparams:
            continue
        return [_drop(P, k, k + 1)]


def _clause_end(P, m, d):
    lls = P.lls
    ll = lls[m]
    ct = ll.toks
    if any(x.kind == 'OP' and x.text == ';' for x in ct):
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
    depth = 0
    for i, x in enumerate(ct):
        if x.kind != 'OP':
            continue
        if x.text in _OPEN:
            depth += 1
        elif x.text in _CLOSE:
            depth -= 1
        elif x.text == ':' and depth == 0:
            if i + 1 < len(ct) and ct[i + 1].kind == 'NAME' and ct[i + 1].text in _TERMS:
                return m + 1
            return


def _while_forever_end(P, k):
    # `while <truthy const>:` block with no `break` anywhere inside and no
    # else clause: control never reaches the statement after it.
    lls = P.lls
    ll = lls[k]
    t = ll.toks
    if not _is_header(ll):
        return
    if any(x.kind == 'OP' and x.text == ';' for x in t):
        return
    ci = _cond_split(t)
    if ci is None or ci != len(t) - 1 or ci < 2:
        return
    if _cond_val(t[1:ci]) is not True:
        return
    b = P.bend[k]
    if b == k + 1:
        return
    if any(x.kind == 'NAME' and x.text == 'break'
           for m in range(k + 1, b) for x in lls[m].toks):
        return
    if b < len(lls) and lls[b].indent == ll.indent and lls[b].toks[0].text == 'else':
        return
    return b


def _term_end(P, k, d):
    if d > 40:
        return
    lls = P.lls
    t = lls[k].toks
    if t[0].kind != 'NAME':
        return
    w = t[0].text
    if w in _TERMS:
        if any(x.kind == 'OP' and x.text == ';' for x in t):
            return
        return k + 1
    if w == 'while':
        return _while_forever_end(P, k)
    if w != 'if':
        return
    ind = lls[k].indent
    total = len(lls)
    m = k
    while True:
        e = _clause_end(P, m, d)
        if e is None:
            return
        if lls[m].toks[0].text == 'else':
            return e
        if e >= total or lls[e].indent != ind:
            return
        if lls[e].toks[0].text not in ('elif', 'else'):
            return
        m = e


def _t_unreach(P):
    lls = P.lls
    total = len(lls)
    for k, ll in enumerate(lls):
        if ll.indent == 0:
            continue
        if ll.toks[0].text in _CLAUSES:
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
        seg = list(range(e, j))
        if not _seg_ok(P, P.scope[k], seg):
            continue
        return [(lls[e].start, lls[j - 1].end, '')]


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
        if tok.text == 'True':
            return True
        if tok.text in ('False', 'None'):
            return False
        return
    if tok.kind == 'NUMBER':
        v = _num(tok.text)
        if v is None:
            return
        return v != 0


def _lit(tok):
    if tok.kind == 'NUMBER':
        return _num(tok.text)
    if tok.kind == 'STRING':
        s = tok.text
        if (len(s) >= 2 and s[0] in '\'"' and s[-1] == s[0] and '\\' not in s
                and '\n' not in s and not s.startswith(s[0] * 3)):
            body = s[1:-1]
            if s[0] not in body:
                return body


# ---------------- constant expression evaluator ----------------

def _chk(v):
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
    try:
        if xs or ys:
            if o == '+' and xs and ys:
                r = x + y
            elif o == '*' and xs != ys:
                c = x if ys else y
                if isinstance(c, float) or c > 1000:
                    raise _Bad()
                r = x * y
            else:
                raise _Bad()
        elif o == '+':
            r = x + y
        elif o == '-':
            r = x - y
        elif o == '*':
            r = x * y
        elif o == '/':
            r = x / y
        elif o == '//':
            r = x // y
        elif o == '%':
            r = x % y
        elif o == '**':
            if isinstance(x, int) and isinstance(y, int):
                if y > 64 or abs(x).bit_length() * max(y, 0) > 64:
                    raise _Bad()
            r = x ** y
        elif o in ('<<', '>>', '&', '|', '^'):
            if isinstance(x, float) or isinstance(y, float):
                raise _Bad()
            if o in ('<<', '>>') and (y < 0 or y > 64):
                raise _Bad()
            if o == '<<':
                r = x << y
            elif o == '>>':
                r = x >> y
            elif o == '&':
                r = x & y
            elif o == '|':
                r = x | y
            else:
                r = x ^ y
        else:
            raise _Bad()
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
    try:
        if o == '==':
            return x == y
        if o == '!=':
            return x != y
        if x is None or y is None:
            raise _Bad()
        if isinstance(x, str) != isinstance(y, str):
            raise _Bad()
        if o == '<':
            return x < y
        if o == '>':
            return x > y
        if o == '<=':
            return x <= y
        if o == '>=':
            return x >= y
    except TypeError:
        raise _Bad()
    raise _Bad()


class _CE(object):
    def setup(self, toks):
        self.t = toks
        self.i = 0
        self.d = 0
        return self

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
        v = self.bor()
        items = [v]
        ops = []
        while True:
            o = self.op_in(_CMPOPS)
            if o is None:
                break
            ops.append(o)
            items.append(self.bor())
        if not ops:
            return v
        for j, o in enumerate(ops):
            if not _cmpv(items[j], o, items[j + 1]):
                return False
        return True

    def bor(self):
        v = self.bxor()
        while self.op_in(('|',)):
            v = _binop(v, '|', self.bxor())
        return v

    def bxor(self):
        v = self.band()
        while self.op_in(('^',)):
            v = _binop(v, '^', self.band())
        return v

    def band(self):
        v = self.shift()
        while self.op_in(('&',)):
            v = _binop(v, '&', self.shift())
        return v

    def shift(self):
        v = self.arith()
        while True:
            o = self.op_in(('<<', '>>'))
            if o is None:
                break
            v = _binop(v, o, self.arith())
        return v

    def arith(self):
        v = self.term()
        while True:
            o = self.op_in(('+', '-'))
            if o is None:
                break
            v = _binop(v, o, self.term())
        return v

    def term(self):
        v = self.factor()
        while True:
            o = self.op_in(('*', '/', '//', '%'))
            if o is None:
                break
            v = _binop(v, o, self.factor())
        return v

    def factor(self):
        o = self.op_in(('-', '+', '~'))
        if o is not None:
            self.d += 1
            if self.d > 60:
                raise _Bad()
            v = _unary(o, self.factor())
            self.d -= 1
            return v
        return self.power()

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
        if x.kind == 'NAME':
            if x.text == 'True':
                return True
            if x.text == 'False':
                return False
            if x.text == 'None':
                return
            raise _Bad()
        if x.kind == 'OP' and x.text == '(':
            v = self.or_()
            if not self.at(')'):
                raise _Bad()
            self.i += 1
            return v
        raise _Bad()


def _ceval(toks):
    # An empty token list fails inside the evaluator and lands in the except.
    try:
        v = _CE().setup(list(toks)).full()
    except Exception:
        return False, None
    return True, v


def _fold_worth(toks):
    n = 0
    prev_str = False
    for x in toks:
        if x.kind == 'STRING':
            if not prev_str:
                n += 1
            prev_str = True
            continue
        prev_str = False
        if x.kind == 'NUMBER':
            n += 1
        elif x.kind == 'NAME':
            if x.text in ('True', 'False', 'None'):
                n += 1
            elif x.text == 'not':
                return True
    return n >= 2


def _fmt2(v):
    # Values are None/bool/int/float/str, whose repr is their source form.
    return repr(v)


# ---------------- constant conditions ----------------

def _cond_split(t):
    depth = 0
    for i in range(1, len(t)):
        x = t[i]
        if x.kind != 'OP':
            continue
        if x.text in _OPEN:
            depth += 1
        elif x.text in _CLOSE:
            depth -= 1
        elif x.text == ':' and depth == 0:
            return i


def _cond_val(toks):
    if len(toks) == 1:
        v = _truth(toks[0])
        if v is not None:
            return v
    ok, v = _ceval(toks)
    if not ok:
        return
    return bool(v)


def _chain(P, bk, ind):
    lls = P.lls
    total = len(lls)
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
    return chain


def _t_const(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) < 3 or t[0].kind != 'NAME' or t[0].text not in ('if', 'while', 'elif'):
            continue
        if ll.indent == 0:
            continue
        ci = _cond_split(t)
        if ci is None or ci < 2:
            continue
        val = _cond_val(t[1:ci])
        if val is None:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        ind = ll.indent
        block = ci == len(t) - 1
        bk = P.bend[k] if block else k + 1
        if block and bk == k + 1:
            continue
        chain = _chain(P, bk, ind)
        kw = t[0].text
        if kw == 'elif':
            if val:
                removed = [x for (a, b, c) in chain for x in range(a, b)]
                if removed and not _seg_ok(P, f, removed):
                    continue
                edits = [(t[0].start, t[ci].end, 'else:')]
                if chain:
                    edits.append((lls[chain[0][0]].start, lls[chain[-1][1] - 1].end, ''))
                return edits
            if not _seg_ok(P, f, list(range(k, bk))):
                continue
            return [(ll.start, lls[bk - 1].end, '')]
        if kw == 'while':
            if val or chain:
                continue
            if not _seg_ok(P, f, list(range(k, bk))):
                continue
            return [_drop(P, k, bk)]
        if val:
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
                edits.append((t[0].start, t[ci + 1].start, ''))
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


# ---------------- temp inlining ----------------

def _rhs_ok(rest):
    depth = 0
    for x in rest:
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
            elif x.text in (';', ':='):
                return False
            elif depth == 0 and (x.text == '=' or x.text in _AUG):
                return False
        elif x.kind == 'NAME' and x.text in ('yield', 'await'):
            return False
    return True


def _region(s, ll):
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
        if _is_header(ll):
            return (1, n - 1, 'other')
        return
    if w == 'for':
        if not _is_header(ll):
            return
        depth = 0
        for i, x in enumerate(s):
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
            elif x.kind == 'NAME' and x.text == 'in' and depth == 0:
                return (i + 1, n - 1, 'other')
        return
    if w in _KW:
        return
    marks = []
    depth = 0
    for i, x in enumerate(s):
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
            elif depth == 0 and (x.text in ('=', ':', ':=') or x.text in _AUG):
                marks.append(i)
    if not marks:
        return (0, n, 'other')
    if marks == [1] and s[1].text == '=' and n > 2:
        return (2, n, 'asg')
    if (marks == [1] and s[1].text in _AUG and n > 2 and s[0].kind == 'NAME'
            and s[0].text not in _KW):
        return (2, n, 'aug')


def _defs_info(P):
    bind = collections.Counter()
    allparams = set()
    for ll in P.lls:
        for nm in _precise_bound(ll):
            bind[nm] += 1
        if _is_def(ll):
            allparams |= _params(ll)
    mods = {}
    for ll in P.lls:
        if ll.indent != 0:
            continue
        tx = [x.text for x in ll.toks]
        if len(tx) == 2 and tx[0] == 'import' and tx[1] in _MODATTR:
            nm = tx[1]
            mname = tx[1]
        elif len(tx) == 4 and tx[0] == 'import' and tx[2] == 'as' and tx[1] in _MODATTR:
            nm = tx[3]
            mname = tx[1]
        else:
            continue
        if bind[nm] == 1 and nm not in allparams:
            mods[nm] = mname
    calls = set()
    for nm in _SAFE_BUILTINS:
        if bind[nm] == 0 and nm not in allparams:
            calls.add(nm)
    defcount = collections.Counter()
    for ll in P.lls:
        if ll.indent == 0 and _is_def(ll):
            dn = _def_name(ll)
            if dn:
                defcount[dn] += 1
    for nm, c in defcount.items():
        if c == 1 and bind[nm] == 1 and nm not in allparams:
            calls.add(nm)
    return calls, mods


def _sure_locals(P, f, k):
    lls = P.lls
    ind = lls[k].indent
    out = set()
    j = k - 1
    while j > f:
        lj = lls[j]
        if lj.indent < ind:
            break
        if lj.indent == ind:
            tj = lj.toks
            if (len(tj) >= 3 and tj[0].kind == 'NAME' and tj[0].text not in _KW
                    and tj[1].kind == 'OP' and tj[1].text == '='):
                out.add(tj[0].text)
        j -= 1
    return out


def _atom_ok(x, loads):
    if x.kind == 'NUMBER':
        return True
    if x.kind == 'STRING':
        return 'f' not in _str_prefix(x.text).lower()
    if x.kind == 'NAME':
        if x.text in ('True', 'False', 'None'):
            return True
        return x.text in loads and x.text not in _KW
    return False


def _mod_has(mods, alias, attr):
    if _DUNDER in attr:
        return False
    mname = mods.get(alias)
    if mname is None:
        return False
    names = _MODATTR.get(mname)
    return names is not None and attr in names


def _prefix_ok(pre, loads, calls, mods):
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
        if (x.kind == 'OP' and x.text in ('-', '+', '~')) or (x.kind == 'NAME' and x.text == 'not'):
            i += 1
            prev_unary = True
            continue
        if nx is not None and x.kind == 'NAME' and x.text not in _KW and nx.kind == 'OP':
            if nx.text == '(' and x.text in calls:
                depth += 1
                i += 2
                prev_unary = False
                continue
            if nx.text == '[' and x.text in loads:
                depth += 1
                i += 2
                prev_unary = False
                continue
            if (nx.text == '=' and i > 0 and pre[i - 1].kind == 'OP'
                    and pre[i - 1].text in ('(', ',')):
                i += 2
                prev_unary = False
                continue
            if (nx.text == '.' and x.text in mods and i + 3 < n
                    and pre[i + 2].kind == 'NAME' and pre[i + 3].kind == 'OP'
                    and pre[i + 3].text == '('
                    and _mod_has(mods, x.text, pre[i + 2].text)):
                depth += 1
                i += 4
                prev_unary = False
                continue
        if (nx is not None and nx.kind == 'OP' and (nx.text == ',' or nx.text in _REALOPS)
                and _atom_ok(x, loads)):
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
    total = len(lls)
    info = None
    for k in range(total - 1):
        ll = lls[k]
        t = ll.toks
        if len(t) < 3 or t[0].kind != 'NAME' or t[0].text in _KW:
            continue
        if t[1].kind != 'OP' or t[1].text != '=':
            continue
        y = t[0].text
        rest = t[2:]
        if not _rhs_ok(rest):
            continue
        n2 = lls[k + 1]
        if n2.indent != ll.indent:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]) or P.scope[k + 1] != f:
            continue
        s = n2.toks
        if any(x.kind == 'OP' and x.text == ';' for x in s):
            continue
        ypos = [i for i, x in enumerate(s) if x.kind == 'NAME' and x.text == y]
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
        rhs_cnt = sum(1 for x in rest if x.kind == 'NAME' and x.text == y)
        if body_cnt != 2 + rhs_cnt:
            continue
        params = _params(lls[f])
        reg = _region(s, n2)
        if reg is None:
            continue
        lo, hi, kind = reg
        if not (lo <= yi < hi):
            continue
        if kind == 'aug':
            if s[0].text == y or s[0].text not in (params | _sure_locals(P, f, k)):
                continue
        whole = (yi == lo and hi == lo + 1)
        if rhs_cnt:
            if y not in params or kind != 'ret' or not whole:
                continue
            if any(x.kind == 'NAME' and x.text in ('lambda', 'for') for x in rest):
                continue
        if yi + 1 < len(s) and s[yi + 1].kind == 'OP' and s[yi + 1].text in ('=', ':='):
            continue
        pre = s[lo:yi]
        if pre:
            if info is None:
                info = _defs_info(P)
            calls, mods = info
            loads = params | _sure_locals(P, f, k)
            if not _prefix_ok(pre, loads, calls | loads, mods):
                continue
        d_y = sum(1 for x in pre if x.kind == 'OP' and x.text in _OPEN)
        d = d_y
        ok = True
        for x in s[yi + 1:hi]:
            if x.kind == 'OP':
                if x.text in _OPEN:
                    d += 1
                elif x.text in _CLOSE:
                    d -= 1
            elif (x.kind == 'NAME' and x.text in ('if', 'for', 'async', 'yield', 'await')
                  and d <= d_y):
                ok = False
                break
        if not ok:
            continue
        etext = P.src[rest[0].start:rest[-1].end]
        nxt_dot = (yi + 1 < len(s) and s[yi + 1].kind == 'OP' and s[yi + 1].text == '.')
        if whole and kind in ('ret', 'asg'):
            new = etext
        elif whole and kind == 'aug' and not (rest[0].kind == 'OP' and rest[0].text == '*'):
            new = etext
        elif len(rest) == 1 and rest[0].kind in ('NAME', 'STRING'):
            new = etext
        elif len(rest) == 1 and rest[0].kind == 'NUMBER' and not nxt_dot:
            new = etext
        else:
            new = '(' + etext + ')'
        return [(ll.start, ll.end, ''), (s[yi].start, s[yi].end, new)]


# ---------------- small removals ----------------

def _try_has_except(P, k):
    lls = P.lls
    ind = lls[k].indent
    j = k - 1
    while j >= 0:
        lj = lls[j]
        if lj.indent < ind:
            return False
        if lj.indent == ind:
            w = lj.toks[0].text
            if w == 'except':
                return True
            if w != 'else':
                return False
        j -= 1
    return False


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
        elif tx == ['finally', ':', 'pass']:
            if _try_has_except(P, k):
                return [(ll.start, ll.end, '')]
        elif tx == ['finally', ':'] and P.bend[k] == k + 2:
            if ([x.text for x in lls[k + 1].toks] == ['pass']
                    and _try_has_except(P, k)):
                return [(ll.start, lls[k + 1].end, '')]


def _t_retnone(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if (len(t) == 2 and t[0].kind == 'NAME' and t[0].text == 'return'
                and t[1].kind == 'NAME' and t[1].text == 'None'):
            f = P.scope[k]
            if f >= 0 and _is_def(lls[f]):
                return [(t[0].end, t[1].end, '')]
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) == 1 and t[0].kind == 'NAME' and t[0].text == 'return':
            f = P.scope[k]
            if f < 0 or not _is_def(lls[f]):
                continue
            if P.bend[f] != k + 1 or f + 1 >= len(lls):
                continue
            if lls[f + 1].indent != ll.indent:
                continue
            if not any(m != k for m in _siblings(P, k)):
                continue
            return [(ll.start, ll.end, '')]


def _lit_stmt(t):
    if all(x.kind == 'STRING' for x in t):
        return all('f' not in _str_prefix(x.text).lower() for x in t)
    if len(t) != 1:
        return False
    x = t[0]
    if x.kind == 'NUMBER':
        return True
    if x.kind == 'NAME':
        return x.text in ('True', 'False', 'None')
    return x.kind == 'OP' and x.text == '...'


def _t_deadexpr(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or not _lit_stmt(t):
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        if t[0].kind == 'STRING' and k == f + 1:
            continue
        if any(m != k for m in _siblings(P, k)):
            return [(ll.start, ll.end, '')]
        return [(t[0].start, t[-1].end, 'pass')]


def _t_continue(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) != 1 or t[0].kind != 'NAME' or t[0].text != 'continue':
            continue
        ind = ll.indent
        j = k - 1
        while j >= 0 and lls[j].indent >= ind:
            j -= 1
        if j < 0 or not _is_header(lls[j]):
            continue
        if _head_word(lls[j]) not in ('for', 'while'):
            continue
        if lls[j + 1].indent != ind or P.bend[j] != k + 1:
            continue
        if not any(m != k for m in _siblings(P, k)):
            continue
        return [(ll.start, ll.end, '')]


def _func_names(P, f):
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


def _pure(toks, safe, d=0):
    if not toks or d > 20:
        return False
    if len(toks) == 1:
        x = toks[0]
        if x.kind == 'NAME':
            return x.text in safe or x.text in ('True', 'False', 'None')
        if x.kind == 'NUMBER':
            return True
        if x.kind == 'STRING':
            return 'f' not in _str_prefix(x.text).lower()
        return x.kind == 'OP' and x.text == '...'
    if all(x.kind == 'STRING' for x in toks):
        return all('f' not in _str_prefix(x.text).lower() for x in toks)
    ok, v = _ceval(toks)
    if ok:
        return True
    parts = _split_top(toks)
    if len(parts) > 1:
        if not parts[-1]:
            parts = parts[:-1]
        return all(p and _pure(p, safe, d + 1) for p in parts)
    first = toks[0]
    if first.kind == 'OP' and first.text in ('(', '[') and _match(toks, 0) == len(toks) - 1:
        inner = toks[1:-1]
        if not inner:
            return True
        parts = _split_top(inner)
        if len(parts) > 1 and not parts[-1]:
            parts = parts[:-1]
        return all(p and _pure(p, safe, d + 1) for p in parts)
    return False


def _t_deadstore(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) < 3 or ll.indent == 0:
            continue
        if t[0].kind != 'NAME' or t[0].text in _KW:
            continue
        if t[1].kind != 'OP' or t[1].text != '=':
            continue
        rest = t[2:]
        if not _rhs_ok(rest):
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        y = t[0].text
        cnt, bad, asn = _func_names(P, f)
        if bad or cnt[y] != 1:
            continue
        if not _pure(rest, ((_params(lls[f]) | _sure_locals(P, f, k)) - asn)):
            continue
        return [_drop(P, k, k + 1)]


def _t_overwrite(P):
    # `y = <pure>` immediately followed by `y = <rhs that never reads y>` in
    # the same block: the first value is never observed.
    lls = P.lls
    total = len(lls)
    for k in range(total - 1):
        ll = lls[k]
        t = ll.toks
        if len(t) < 3 or ll.indent == 0:
            continue
        if t[0].kind != 'NAME' or t[0].text in _KW:
            continue
        if t[1].kind != 'OP' or t[1].text != '=':
            continue
        rest = t[2:]
        if not _rhs_ok(rest):
            continue
        n2 = lls[k + 1]
        if n2.indent != ll.indent:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]) or P.scope[k + 1] != f:
            continue
        s = n2.toks
        if len(s) < 3 or s[0].kind != 'NAME' or s[0].text != t[0].text:
            continue
        if s[1].kind != 'OP' or s[1].text != '=':
            continue
        srest = s[2:]
        if not _rhs_ok(srest):
            continue
        y = t[0].text
        if any(x.kind == 'NAME' and x.text == y for x in srest):
            continue
        if _fstr_words(srest)[y]:
            continue
        cnt, bad, asn = _func_names(P, f)
        if bad:
            continue
        risky = False
        for m in range(f + 1, P.bend[f]):
            for x in lls[m].toks:
                if x.kind == 'NAME' and x.text in _OVERWRITE_RISK:
                    risky = True
        if risky:
            continue
        if not _pure(rest, ((_params(lls[f]) | _sure_locals(P, f, k)) - asn)):
            continue
        return [_drop(P, k, k + 1)]


def _simple_params(toks):
    for x in toks:
        if x.kind == 'OP' and x.text in _OPEN:
            return False
    parts = _split_top(toks)
    if parts and not parts[-1]:
        parts = parts[:-1]
    for p in parts:
        if not p:
            return False
        tx = [x.text for x in p]
        kinds = [x.kind for x in p]
        if tx == ['*'] or tx == ['/']:
            continue
        if len(p) == 2 and tx[0] in ('*', '**') and kinds[1] == 'NAME':
            continue
        if len(p) == 1 and kinds[0] == 'NAME' and tx[0] not in _KW:
            continue
        if len(p) == 3 and kinds[0] == 'NAME' and tx[1] == '=':
            dv = p[2]
            if dv.kind == 'NUMBER' or (dv.kind == 'NAME' and dv.text in ('True', 'False', 'None')):
                continue
            if dv.kind == 'STRING' and 'f' not in _str_prefix(dv.text).lower():
                continue
        return False
    return True


def _t_deadfunc(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 5 or not _is_header(ll):
            continue
        if t[0].kind != 'NAME' or t[0].text != 'def' or t[1].kind != 'NAME':
            continue
        if t[2].text != '(' or t[-2].text != ')' or _match(t, 2) != len(t) - 2:
            continue
        if k > 0 and lls[k - 1].toks[0].text == '@':
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        if not _simple_params(list(t[3:-2])):
            continue
        name = t[1].text
        cnt, bad, asn = _func_names(P, f)
        if bad or cnt[name] != 1:
            continue
        return [_drop(P, k, P.bend[k])]


# ---------------- constant folding ----------------

def _try_fold(toks):
    # _fold_worth is False for an empty token list.
    if not _fold_worth(toks):
        return
    ok, v = _ceval(toks)
    if not ok:
        return
    return (toks[0].start, toks[-1].end, _fmt2(v))


def _t_cfold(P):
    for ll in P.lls:
        t = ll.toks
        n = len(t)
        if any(x.kind == 'OP' and x.text == ';' for x in t):
            continue
        spans = []
        h = t[0]
        if h.kind == 'NAME' and h.text == 'return':
            if n > 1:
                spans.append((1, n))
        elif h.kind == 'NAME' and h.text in ('if', 'elif', 'while'):
            ci = _cond_split(t)
            if ci is not None and ci > 1:
                spans.append((1, ci))
        elif (n > 2 and h.kind == 'NAME' and h.text not in _KW and t[1].kind == 'OP'
              and (t[1].text == '=' or t[1].text in _AUG) and _rhs_ok(t[2:])):
            spans.append((2, n))
        for i in range(n):
            x = t[i]
            if x.kind == 'OP' and x.text in _OPEN:
                j = _match(t, i)
                if j is not None and j > i + 1:
                    spans.append((i + 1, j))
        for a, b in spans:
            e = _try_fold(t[a:b])
            if e is not None:
                return [e]


def _calc(x, op, y):
    try:
        xs = isinstance(x, str)
        ys = isinstance(y, str)
        if xs or ys:
            if op == '+' and xs and ys:
                r = x + y
            elif op == '*' and xs != ys:
                if xs:
                    s, c = x, y
                else:
                    s, c = y, x
                if not isinstance(c, int) or c < 0 or c > 1000:
                    return
                r = s * c
            else:
                return
            if len(r) > 200:
                return
            return r
        if op == '<':
            return x < y
        if op == '>':
            return x > y
        if op == '<=':
            return x <= y
        if op == '>=':
            return x >= y
        if op == '==':
            return x == y
        if op == '!=':
            return x != y
        if op == '+':
            r = x + y
        elif op == '-':
            r = x - y
        elif op == '*':
            r = x * y
        elif op in ('/', '//', '%'):
            if y == 0:
                return
            if op == '/':
                r = x / y
            elif op == '//':
                r = x // y
            else:
                r = x % y
        elif op == '**':
            if isinstance(x, int) and isinstance(y, int):
                if y > 64 or x.bit_length() * y > 64:
                    return
            r = x ** y
        else:
            return
    except (ArithmeticError, ValueError, TypeError):
        return
    if isinstance(r, bool):
        return
    if isinstance(r, float):
        if not math.isfinite(r):
            return
        return r
    if isinstance(r, int):
        if abs(r) >= 2 ** 64:
            return
        return r


def _fmt(r):
    # Results are bool/int/float/str, whose repr is their source form.
    return repr(r)


def _prev_ok(p, o):
    if p is None:
        return True
    if p.kind in ('OP', 'NAME') and p.text in _ARITH_PREV:
        return True
    if p.kind != 'OP':
        return False
    if p.text in ('**', '~'):
        return o == '**'
    if p.text in ('-', '+') and o in ('//', '%'):
        return False
    pp = _BPREC.get(p.text)
    if pp is None:
        return False
    return pp < _BPREC[o]


def _next_ok(n, o):
    if n is None:
        return True
    if n.kind in ('OP', 'NAME') and n.text in _ARITH_NEXT:
        return True
    if n.kind != 'OP':
        return False
    np_ = _BPREC.get(n.text)
    if np_ is None or n.text == '**':
        return False
    return np_ <= _BPREC[o]


def _t_fold(P):
    for ll in P.lls:
        t = ll.toks
        nt = len(t)
        for i in range(nt - 2):
            a, o, b = t[i], t[i + 1], t[i + 2]
            if o.kind != 'OP':
                continue
            if a.kind not in ('NUMBER', 'STRING') or b.kind not in ('NUMBER', 'STRING'):
                continue
            op = o.text
            if op not in _FOLDOPS and op not in _CMPOPS:
                continue
            x = _lit(a)
            y = _lit(b)
            if x is None or y is None:
                continue
            p = t[i - 1] if i > 0 else None
            n = t[i + 3] if i + 3 < nt else None
            if op in _CMPOPS:
                if isinstance(x, str) or isinstance(y, str):
                    continue
                if p is not None and not (p.kind in ('OP', 'NAME') and p.text in _CMP_PREV):
                    continue
                if n is not None and not (n.kind in ('OP', 'NAME') and n.text in _CMP_NEXT):
                    continue
            else:
                if not _prev_ok(p, op) or not _next_ok(n, op):
                    continue
            r = _calc(x, op, y)
            if r is None:
                continue
            return [(a.start, b.end, _fmt(r))]


# ---------------- extra safe removals ----------------

def _t_assert(P):
    # `assert <truthy constant>[, msg]` never fails and never evaluates msg.
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 2:
            continue
        if t[0].kind != 'NAME' or t[0].text != 'assert':
            continue
        if any(x.kind == 'OP' and x.text in (';', ':=') for x in t):
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        parts = _split_top(list(t[1:]))
        if not parts[0] or len(parts) > 2:
            continue
        if _cond_val(parts[0]) is not True:
            continue
        if not _seg_ok(P, f, [k]):
            continue
        return [_drop(P, k, k + 1)]


def _t_forempty(P):
    # `for x in ()/[]/{}/'':` with no else clause never runs its body.
    lls = P.lls
    total = len(lls)
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 5 or not _is_header(ll):
            continue
        if t[0].kind != 'NAME' or t[0].text != 'for':
            continue
        bk = P.bend[k]
        if bk == k + 1:
            continue
        depth = 0
        ii = None
        for i in range(1, len(t)):
            x = t[i]
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
            elif x.kind == 'NAME' and x.text == 'in' and depth == 0:
                ii = i
                break
        if ii is None or ii < 2:
            continue
        it = t[ii + 1:-1]
        tx = [x.text for x in it]
        empty = (len(it) == 2 and it[0].kind == 'OP'
                 and tx in (['(', ')'], ['[', ']'], ['{', '}']))
        if not empty and len(it) == 1 and it[0].kind == 'STRING':
            empty = _lit(it[0]) == ''
        if not empty:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        if bk < total and lls[bk].indent == ll.indent and lls[bk].toks[0].text == 'else':
            continue
        if not _seg_ok(P, f, list(range(k, bk))):
            continue
        return [_drop(P, k, bk)]


def _bound_names(P):
    bound = set()
    for ll in P.lls:
        bound |= _precise_bound(ll)
        if _is_def(ll):
            bound |= _params(ll)
    return bound


def _t_reraise(P):
    # `try: BODY` with exactly one handler `except [BuiltinExc]: raise` and no
    # else/finally re-raises whatever it catches: keep BODY only.
    lls = P.lls
    total = len(lls)
    bound = None
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) != 2:
            continue
        if t[0].kind != 'NAME' or t[0].text != 'try' or t[1].text != ':':
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        bk = P.bend[k]
        if bk == k + 1 or bk >= total:
            continue
        e = lls[bk]
        if e.indent != ll.indent:
            continue
        et = e.toks
        tx = [x.text for x in et]
        if not tx or tx[0] != 'except' or et[0].kind != 'NAME':
            continue
        if tx[-1] == ':' and _is_header(e):
            head = et[:-1]
            if P.bend[bk] != bk + 2:
                continue
            rl = lls[bk + 1]
            if len(rl.toks) != 1 or rl.toks[0].kind != 'NAME' or rl.toks[0].text != 'raise':
                continue
            eb = bk + 2
        elif len(et) >= 3 and tx[-2:] == [':', 'raise'] and et[-1].kind == 'NAME':
            head = et[:-2]
            if P.bend[bk] != bk + 1:
                continue
            eb = bk + 1
        else:
            continue
        if len(head) == 1:
            pass
        elif len(head) == 2 and head[1].kind == 'NAME' and head[1].text in _EXC_NAMES:
            if bound is None:
                bound = _bound_names(P)
            if head[1].text in bound:
                continue
        else:
            continue
        if eb < total and lls[eb].indent == ll.indent and lls[eb].toks[0].text in _CLAUSES:
            continue
        delta = lls[k + 1].indent - ll.indent
        edits = [(ll.start, lls[k + 1].start, '')]
        if not _dedent(P, k + 1, bk, delta, edits):
            continue
        edits.append((e.start, lls[eb - 1].end, ''))
        return edits


def _t_notnot(P):
    # In an if/elif/while test only truthiness matters: `not not X` -> `X`.
    for ll in P.lls:
        t = ll.toks
        if len(t) < 5 or t[0].kind != 'NAME' or t[0].text not in ('if', 'elif', 'while'):
            continue
        if not (t[1].kind == 'NAME' and t[1].text == 'not'
                and t[2].kind == 'NAME' and t[2].text == 'not'):
            continue
        ci = _cond_split(t)
        if ci is None or ci < 4:
            continue
        rest = t[3:ci]
        depth = 0
        ok = True
        for x in rest:
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
                elif depth == 0 and x.text in (',', ':=', ';'):
                    ok = False
                    break
            elif (x.kind == 'NAME' and depth == 0
                  and x.text in ('and', 'or', 'if', 'else', 'lambda', 'for')):
                ok = False
                break
        if not ok:
            continue
        return [(t[1].start, t[3].start, '')]


def _t_ternary(P):
    # `return A if <const> else B` / `x = A if <const> else B` -> keep one arm.
    for ll in P.lls:
        t = ll.toks
        n = len(t)
        if any(x.kind == 'OP' and x.text == ';' for x in t):
            continue
        h = t[0]
        if h.kind == 'NAME' and h.text == 'return':
            lo = 1
        elif (n > 2 and h.kind == 'NAME' and h.text not in _KW and t[1].kind == 'OP'
              and t[1].text == '='):
            lo = 2
        else:
            continue
        span = list(t[lo:])
        if len(span) < 5 or not _rhs_ok(span):
            continue
        depth = 0
        ifs = []
        elses = []
        bad = False
        for i, x in enumerate(span):
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
                elif depth == 0 and (x.text == ',' or i == 0 and x.text in ('*', '**')):
                    bad = True
            elif x.kind == 'NAME' and depth == 0:
                if x.text == 'if':
                    ifs.append(i)
                elif x.text == 'else':
                    elses.append(i)
                elif x.text in ('lambda', 'for', 'async'):
                    bad = True
        if bad or len(ifs) != 1 or len(elses) != 1:
            continue
        a = ifs[0]
        c = elses[0]
        if not (0 < a and a + 1 < c and c < len(span) - 1):
            continue
        val = _cond_val(span[a + 1:c])
        if val is None:
            continue
        keep = span[:a] if val else span[c + 1:]
        new = P.src[keep[0].start:keep[-1].end]
        return [(span[0].start, span[-1].end, new)]


_TRANSFORMS = (_t_imports, _t_dupimport, _t_unreach, _t_const, _t_retnone, _t_pass,
               _t_deadexpr, _t_continue, _t_deadstore, _t_overwrite, _t_deadfunc,
               _t_temp, _t_cfold, _t_fold,
               _t_assert, _t_forempty, _t_reraise, _t_notnot, _t_ternary)


def _step(src):
    P = _parse(src)
    for fn in _TRANSFORMS:
        # A transform that fails, or whose result no longer tokenizes, is
        # skipped so the remaining transforms still get their chance.
        try:
            edits = fn(P)
            if not edits:
                continue
            out = _apply(src, edits)
            if out == src:
                continue
            _parse(out)
        except Exception:
            continue
        return out


def shrink_code(code: str) -> str:
    if not isinstance(code, str):
        return code
    cur = code
    try:
        for _ in range(2000):
            nxt = _step(cur)
            if nxt is None or nxt == cur:
                break
            cur = nxt
    except Exception:
        pass
    # cur differs from code only when some step changed the text.
    return cur
```

沒通過的版本 2，失敗原因：
- 題庫：可縮短的 24 段只縮短了 21 段，門檻是 22 段
```python
import re
import collections
import itertools
import math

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
_MODATTR = dict((k, frozenset(v.split())) for k, v in _ATTR_RAW.items())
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
_FROM = dict((k, frozenset(v.split())) for k, v in _FROM_RAW.items())
_IMPORT_RISK = frozenset(('globals', 'locals', 'vars', 'eval', 'exec', 'getattr',
                          'importlib', 'modules', 'dir'))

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
_EXC_NAMES = frozenset((
    'BaseException', 'Exception', 'ValueError', 'TypeError', 'KeyError',
    'IndexError', 'RuntimeError', 'ZeroDivisionError', 'AttributeError',
    'StopIteration', 'NotImplementedError', 'ArithmeticError', 'LookupError',
    'AssertionError', 'OverflowError', 'NameError', 'UnboundLocalError',
    'RecursionError'))
_REALOPS = frozenset(('+', '-', '*', '/', '//', '%', '**', '@', '<', '>',
                      '<=', '>=', '==', '!=', '|', '&', '^', '<<', '>>'))
_CMPOPS = frozenset(('<', '>', '<=', '>=', '==', '!='))
_FOLDOPS = frozenset(('+', '-', '*', '/', '//', '%', '**'))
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
_LIM = 2 ** 64
_OVERWRITE_RISK = frozenset(('try', 'with', 'lambda', 'def', 'class', 'yield',
                             'await', 'except', 'finally', 'async'))
# Methods of str whose attribute lookup on a plain string literal is pure and
# can never fail.
_STR_METHODS = frozenset((
    'join split rsplit strip lstrip rstrip replace upper lower title capitalize '
    'casefold swapcase startswith endswith count find rfind index rindex center '
    'ljust rjust zfill splitlines partition rpartition format format_map encode '
    'expandtabs isdigit isalpha isalnum isspace isupper islower istitle isnumeric '
    'isdecimal isidentifier isprintable translate').split())
# Tokens before a name that make that occurrence something other than a load.
_BIND_PREV = frozenset(('.', '@', 'def', 'class', 'for', 'as', 'import', 'from',
                        'global', 'nonlocal', 'del', 'lambda', 'is'))

Tok = collections.namedtuple('Tok', 'kind text start end')
LL = collections.namedtuple('LL', 'toks indent start end')
Prog = collections.namedtuple('Prog', 'src lls isl bend scope')

_NAME_RE = re.compile(r'[^\W\d]\w*')
_NUM_RE = re.compile(
    r'0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|'
    r'(?:[0-9][0-9_]*(?:\.[0-9_]*)?|\.[0-9][0-9_]*)(?:[eE][+-]?[0-9][0-9_]*)?[jJ]?')
_DEC_RE = re.compile(r'[0-9][0-9_]*')
_RADIX_RE = re.compile(r'0[xXoObB][0-9a-fA-F_]+')
_FLT_RE = re.compile(r'[0-9_]*\.?[0-9_]*(?:[eE][+-]?[0-9_]+)?')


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
    return len(t) > 1 and t[-1].kind == 'OP' and t[-1].text == ':'


def _is_def(ll):
    return _is_header(ll) and _head_word(ll) == 'def'


def _def_name(ll):
    t = ll.toks
    i = 1 if t[0].text == 'def' else 2
    if i < len(t) and t[i].kind == 'NAME':
        return t[i].text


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


def _str_prefix(s):
    return re.match('[^\'"]*', s).group()


def _fstr_words(toks):
    out = collections.Counter()
    for x in toks:
        if x.kind == 'STRING' and 'f' in _str_prefix(x.text).lower():
            out.update(_NAME_RE.findall(x.text))
    return out


def _params(ll):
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
        if depth == 1:
            if lam:
                if x.kind == 'OP' and x.text == ':':
                    lam = False
                continue
            if x.kind == 'NAME' and x.text == 'lambda':
                lam = True
                expect = False
                continue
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


def _match(t, i):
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


def _top_split(toks, word):
    # Split at a top-level keyword such as `and` / `or`.
    parts = [[]]
    depth = 0
    for x in toks:
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
        elif x.kind == 'NAME' and x.text == word and depth == 0:
            parts.append([])
            continue
        parts[-1].append(x)
    return parts


def _bool_shape_ok(toks):
    # Only plain and/or/not chains of simple operands at the top level.
    depth = 0
    for x in toks:
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
            elif depth == 0 and x.text in (',', ':=', ';', ':', '='):
                return False
        elif (x.kind == 'NAME' and depth == 0
              and x.text in ('if', 'else', 'lambda', 'for', 'yield', 'await', 'async')):
            return False
    return depth == 0


def _precise_bound(ll):
    t = ll.toks
    n = len(t)
    names = set()
    depth = 0
    for idx in range(n):
        x = t[idx]
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
            elif x.text == ':=':
                if idx > 0 and t[idx - 1].kind == 'NAME':
                    names.add(t[idx - 1].text)
            elif depth == 0 and (x.text == '=' or x.text in _AUG):
                for z in t[:idx]:
                    if z.kind == 'NAME':
                        names.add(z.text)
            continue
        if x.kind != 'NAME':
            continue
        w = x.text
        if w in ('as', 'def', 'class'):
            if idx + 1 < n and t[idx + 1].kind == 'NAME':
                names.add(t[idx + 1].text)
        elif w in ('import', 'global', 'nonlocal', 'del'):
            for z in t[idx + 1:]:
                if z.kind == 'NAME':
                    names.add(z.text)
        elif w in ('for', 'lambda'):
            d2 = 0
            for z in t[idx + 1:]:
                if z.kind == 'OP' and z.text in _OPEN:
                    d2 += 1
                elif z.kind == 'OP' and z.text in _CLOSE:
                    d2 -= 1
                    if d2 < 0:
                        break
                elif d2 == 0 and ((w == 'for' and z.kind == 'NAME' and z.text == 'in')
                                  or (w == 'lambda' and z.kind == 'OP' and z.text == ':')):
                    break
                if z.kind == 'NAME':
                    names.add(z.text)
        elif w in ('match', 'case') and idx == 0:
            for z in t:
                if z.kind == 'NAME':
                    names.add(z.text)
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
    if any(x.kind == 'NAME' and x.text in ('yield', 'await', 'global', 'nonlocal')
           for ll in lines for x in ll.toks):
        return False
    cands = set()
    for ll in lines:
        cands |= _precise_bound(ll)
    cands -= _KW
    outside = collections.Counter()
    for m in itertools.chain((f,), range(f + 1, P.bend[f])):
        if m in segset:
            continue
        for x in P.lls[m].toks:
            if x.kind == 'NAME':
                outside[x.text] += 1
        outside.update(_fstr_words(P.lls[m].toks))
    params = _params(P.lls[f])
    return not any(outside[nm] and not _strict_local(P, f, nm, segset, params)
                   for nm in cands)


def _import_ok(mod, core, wide):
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
        if t[0].kind != 'NAME' or t[0].text not in ('import', 'from'):
            continue
        ok = True
        paren = False
        for x in t:
            if x.kind == 'OP':
                if x.text in ('(', ')'):
                    paren = True
                elif x.text not in (',', '.'):
                    ok = False
            elif x.kind != 'NAME':
                ok = False
        if not ok:
            continue
        texts = [x.text for x in t if not (x.kind == 'OP' and x.text in ('(', ')'))]
        own = collections.Counter(texts)
        if texts[0] == 'import':
            if paren:
                continue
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
            if _DUNDER in mod:
                continue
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
        if paren and len(items) > 1 and not items[-1]:
            items.pop()
        if not items or any(not it for it in items):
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
            if cnt[bound] - own[bound] <= 0 and _import_ok(mod, core, wide):
                removed = True
            else:
                keep.append(''.join(' as ' if s == 'as' else s for s in it))
        if not ok or not removed:
            continue
        if keep:
            return [(t[0].start, t[-1].end, prefix + ', '.join(keep))]
        return [_drop(P, k, k + 1)]


def _t_dupimport(P):
    # A second, identical top-level `import M` / `from M import N` of a known
    # module rebinds the same name to the same cached object: drop it.
    lls = P.lls
    bind = collections.Counter()
    allparams = set()
    for ll in lls:
        for nm in _precise_bound(ll):
            bind[nm] += 1
        if _is_def(ll):
            allparams |= _params(ll)
    forms = []
    count = collections.Counter()
    for k, ll in enumerate(lls):
        forms.append(None)
        if ll.indent != 0:
            continue
        t = ll.toks
        tx = tuple(x.text for x in t)
        if (len(tx) == 2 and tx[0] == 'import' and t[1].kind == 'NAME'
                and tx[1] in _MODNAMES):
            nm = tx[1]
        elif (len(tx) == 4 and tx[0] == 'from' and tx[2] == 'import'
              and t[1].kind == 'NAME' and t[3].kind == 'NAME'
              and tx[1] in _MODATTR and tx[3] in _MODATTR[tx[1]]):
            nm = tx[3]
        else:
            continue
        if _DUNDER in nm:
            continue
        forms[k] = (tx, nm)
        count[tx] += 1
    seen = set()
    for k, fm in enumerate(forms):
        if fm is None:
            continue
        tx, nm = fm
        if tx not in seen:
            seen.add(tx)
            continue
        if count[tx] < 2 or bind[nm] != count[tx] or nm in allparams:
            continue
        return [_drop(P, k, k + 1)]


def _clause_end(P, m, d):
    lls = P.lls
    ll = lls[m]
    ct = ll.toks
    if any(x.kind == 'OP' and x.text == ';' for x in ct):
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
    depth = 0
    for i, x in enumerate(ct):
        if x.kind != 'OP':
            continue
        if x.text in _OPEN:
            depth += 1
        elif x.text in _CLOSE:
            depth -= 1
        elif x.text == ':' and depth == 0:
            if i + 1 < len(ct) and ct[i + 1].kind == 'NAME' and ct[i + 1].text in _TERMS:
                return m + 1
            return


def _while_forever_end(P, k):
    # `while <truthy const>:` block with no `break` anywhere inside and no
    # else clause: control never reaches the statement after it.
    lls = P.lls
    ll = lls[k]
    t = ll.toks
    if not _is_header(ll):
        return
    if any(x.kind == 'OP' and x.text == ';' for x in t):
        return
    ci = _cond_split(t)
    if ci is None or ci != len(t) - 1 or ci < 2:
        return
    if _cond_val(t[1:ci]) is not True:
        return
    b = P.bend[k]
    if b == k + 1:
        return
    if any(x.kind == 'NAME' and x.text == 'break'
           for m in range(k + 1, b) for x in lls[m].toks):
        return
    if b < len(lls) and lls[b].indent == ll.indent and lls[b].toks[0].text == 'else':
        return
    return b


def _try_end(P, k, d):
    # `try:` whose body always leaves (return/raise/...) and whose every
    # except handler also always leaves: nothing after the whole statement
    # can run.
    lls = P.lls
    ll = lls[k]
    t = ll.toks
    if len(t) != 2 or t[1].kind != 'OP' or t[1].text != ':':
        return
    e = _clause_end(P, k, d)
    if e is None:
        return
    ind = ll.indent
    total = len(lls)
    m = e
    seen = False
    while (m < total and lls[m].indent == ind and lls[m].toks[0].kind == 'NAME'
           and lls[m].toks[0].text in ('except', 'else', 'finally')):
        w2 = lls[m].toks[0].text
        if w2 == 'except' and _clause_end(P, m, d) is None:
            return
        seen = True
        m = P.bend[m] if _is_header(lls[m]) else m + 1
    if not seen:
        return
    return m


def _term_end(P, k, d):
    if d > 40:
        return
    lls = P.lls
    t = lls[k].toks
    if t[0].kind != 'NAME':
        return
    w = t[0].text
    if w in _TERMS:
        if any(x.kind == 'OP' and x.text == ';' for x in t):
            return
        return k + 1
    if w == 'while':
        return _while_forever_end(P, k)
    if w == 'try':
        return _try_end(P, k, d)
    if w != 'if':
        return
    ind = lls[k].indent
    total = len(lls)
    m = k
    while True:
        e = _clause_end(P, m, d)
        if e is None:
            return
        if lls[m].toks[0].text == 'else':
            return e
        if e >= total or lls[e].indent != ind:
            return
        if lls[e].toks[0].text not in ('elif', 'else'):
            return
        m = e


def _t_unreach(P):
    lls = P.lls
    total = len(lls)
    for k, ll in enumerate(lls):
        if ll.indent == 0:
            continue
        if ll.toks[0].text in _CLAUSES:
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
        seg = list(range(e, j))
        if not _seg_ok(P, P.scope[k], seg):
            continue
        return [(lls[e].start, lls[j - 1].end, '')]


def _num(s):
    if _DEC_RE.fullmatch(s):
        try:
            return int(s.replace('_', ''))
        except ValueError:
            return
    if _RADIX_RE.fullmatch(s):
        try:
            return int(s.replace('_', ''), 0)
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
        if tok.text == 'True':
            return True
        if tok.text in ('False', 'None'):
            return False
        return
    if tok.kind == 'NUMBER':
        v = _num(tok.text)
        if v is None:
            return
        return v != 0


def _lit(tok):
    if tok.kind == 'NUMBER':
        return _num(tok.text)
    if tok.kind == 'STRING':
        s = tok.text
        if (len(s) >= 2 and s[0] in '\'"' and s[-1] == s[0] and '\\' not in s
                and '\n' not in s and not s.startswith(s[0] * 3)):
            body = s[1:-1]
            if s[0] not in body:
                return body


# ---------------- constant expression evaluator ----------------

def _chk(v):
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
    try:
        if xs or ys:
            if o == '+' and xs and ys:
                r = x + y
            elif o == '*' and xs != ys:
                c = x if ys else y
                if isinstance(c, float) or c > 1000:
                    raise _Bad()
                r = x * y
            else:
                raise _Bad()
        elif o == '+':
            r = x + y
        elif o == '-':
            r = x - y
        elif o == '*':
            r = x * y
        elif o == '/':
            r = x / y
        elif o == '//':
            r = x // y
        elif o == '%':
            r = x % y
        elif o == '**':
            if isinstance(x, int) and isinstance(y, int):
                if y > 64 or abs(x).bit_length() * max(y, 0) > 64:
                    raise _Bad()
            r = x ** y
        elif o in ('<<', '>>', '&', '|', '^'):
            if isinstance(x, float) or isinstance(y, float):
                raise _Bad()
            if o in ('<<', '>>') and (y < 0 or y > 64):
                raise _Bad()
            if o == '<<':
                r = x << y
            elif o == '>>':
                r = x >> y
            elif o == '&':
                r = x & y
            elif o == '|':
                r = x | y
            else:
                r = x ^ y
        else:
            raise _Bad()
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
    try:
        if o == '==':
            return x == y
        if o == '!=':
            return x != y
        if x is None or y is None:
            raise _Bad()
        if isinstance(x, str) != isinstance(y, str):
            raise _Bad()
        if o == '<':
            return x < y
        if o == '>':
            return x > y
        if o == '<=':
            return x <= y
        if o == '>=':
            return x >= y
    except TypeError:
        raise _Bad()
    raise _Bad()


class _CE(object):
    def setup(self, toks):
        self.t = toks
        self.i = 0
        self.d = 0
        return self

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
        v = self.bor()
        items = [v]
        ops = []
        while True:
            o = self.op_in(_CMPOPS)
            if o is None:
                break
            ops.append(o)
            items.append(self.bor())
        if not ops:
            return v
        for j, o in enumerate(ops):
            if not _cmpv(items[j], o, items[j + 1]):
                return False
        return True

    def bor(self):
        v = self.bxor()
        while self.op_in(('|',)):
            v = _binop(v, '|', self.bxor())
        return v

    def bxor(self):
        v = self.band()
        while self.op_in(('^',)):
            v = _binop(v, '^', self.band())
        return v

    def band(self):
        v = self.shift()
        while self.op_in(('&',)):
            v = _binop(v, '&', self.shift())
        return v

    def shift(self):
        v = self.arith()
        while True:
            o = self.op_in(('<<', '>>'))
            if o is None:
                break
            v = _binop(v, o, self.arith())
        return v

    def arith(self):
        v = self.term()
        while True:
            o = self.op_in(('+', '-'))
            if o is None:
                break
            v = _binop(v, o, self.term())
        return v

    def term(self):
        v = self.factor()
        while True:
            o = self.op_in(('*', '/', '//', '%'))
            if o is None:
                break
            v = _binop(v, o, self.factor())
        return v

    def factor(self):
        o = self.op_in(('-', '+', '~'))
        if o is not None:
            self.d += 1
            if self.d > 60:
                raise _Bad()
            v = _unary(o, self.factor())
            self.d -= 1
            return v
        return self.power()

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
        if x.kind == 'NAME':
            if x.text == 'True':
                return True
            if x.text == 'False':
                return False
            if x.text == 'None':
                return
            raise _Bad()
        if x.kind == 'OP' and x.text == '(':
            v = self.or_()
            if not self.at(')'):
                raise _Bad()
            self.i += 1
            return v
        raise _Bad()


def _ceval(toks):
    # An empty token list fails inside the evaluator and lands in the except.
    try:
        v = _CE().setup(list(toks)).full()
    except Exception:
        return False, None
    return True, v


def _fold_worth(toks):
    n = 0
    prev_str = False
    for x in toks:
        if x.kind == 'STRING':
            if not prev_str:
                n += 1
            prev_str = True
            continue
        prev_str = False
        if x.kind == 'NUMBER':
            n += 1
        elif x.kind == 'NAME':
            if x.text in ('True', 'False', 'None'):
                n += 1
            elif x.text == 'not':
                return True
    return n >= 2


def _fmt2(v):
    # Values are None/bool/int/float/str, whose repr is their source form.
    return repr(v)


# ---------------- constant conditions ----------------

def _cond_split(t):
    depth = 0
    for i in range(1, len(t)):
        x = t[i]
        if x.kind != 'OP':
            continue
        if x.text in _OPEN:
            depth += 1
        elif x.text in _CLOSE:
            depth -= 1
        elif x.text == ':' and depth == 0:
            return i


def _plain_val(toks):
    if len(toks) == 1:
        v = _truth(toks[0])
        if v is not None:
            return v
    ok, v = _ceval(toks)
    if not ok:
        return
    return bool(v)


def _sc_val(toks):
    # Short-circuit truth value: decided by constants before any non-constant
    # operand is ever evaluated (`False and X`, `True or X`, ...).
    if not toks or not _bool_shape_ok(toks):
        return
    for disj in _top_split(toks, 'or'):
        if not disj:
            return
        dv = True
        for conj in _top_split(disj, 'and'):
            if not conj:
                return
            v = _plain_val(conj)
            if v is None:
                return
            if not v:
                dv = False
                break
        if dv:
            return True
    return False


def _cond_val(toks):
    v = _plain_val(toks)
    if v is not None:
        return v
    return _sc_val(toks)


def _chain(P, bk, ind):
    lls = P.lls
    total = len(lls)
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
    return chain


def _t_const(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) < 3 or t[0].kind != 'NAME' or t[0].text not in ('if', 'while', 'elif'):
            continue
        if ll.indent == 0:
            continue
        ci = _cond_split(t)
        if ci is None or ci < 2:
            continue
        val = _cond_val(t[1:ci])
        if val is None:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        ind = ll.indent
        block = ci == len(t) - 1
        bk = P.bend[k] if block else k + 1
        if block and bk == k + 1:
            continue
        chain = _chain(P, bk, ind)
        kw = t[0].text
        if kw == 'elif':
            if val:
                removed = [x for (a, b, c) in chain for x in range(a, b)]
                if removed and not _seg_ok(P, f, removed):
                    continue
                edits = [(t[0].start, t[ci].end, 'else:')]
                if chain:
                    edits.append((lls[chain[0][0]].start, lls[chain[-1][1] - 1].end, ''))
                return edits
            if not _seg_ok(P, f, list(range(k, bk))):
                continue
            return [(ll.start, lls[bk - 1].end, '')]
        if kw == 'while':
            if val or chain:
                continue
            if not _seg_ok(P, f, list(range(k, bk))):
                continue
            return [_drop(P, k, bk)]
        if val:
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
                edits.append((t[0].start, t[ci + 1].start, ''))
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


# ---------------- temp inlining ----------------

def _rhs_ok(rest):
    depth = 0
    for x in rest:
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
            elif x.text in (';', ':='):
                return False
            elif depth == 0 and (x.text == '=' or x.text in _AUG):
                return False
        elif x.kind == 'NAME' and x.text in ('yield', 'await'):
            return False
    return True


def _region(s, ll):
    h = s[0]
    if h.kind != 'NAME':
        return
    w = h.text
    n = len(s)
    if w == 'return':
        return (1, n, 'ret')
    if w == 'yield':
        if n > 1 and s[1].kind == 'NAME' and s[1].text == 'from':
            return (2, n, 'other')
        return (1, n, 'ret')
    if w == 'raise':
        return (1, n, 'other')
    if w == 'assert':
        # Only the tested expression always runs; the message is lazy.
        depth = 0
        for i, x in enumerate(s):
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
                elif x.text == ',' and depth == 0:
                    return (1, i, 'other')
        return (1, n, 'other')
    if w == 'if':
        if _is_header(ll):
            return (1, n - 1, 'other')
        return
    if w == 'for':
        if not _is_header(ll):
            return
        depth = 0
        for i, x in enumerate(s):
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
            elif x.kind == 'NAME' and x.text == 'in' and depth == 0:
                return (i + 1, n - 1, 'other')
        return
    if w in _KW:
        return
    marks = []
    depth = 0
    for i, x in enumerate(s):
        if x.kind == 'OP':
            if x.text in _OPEN:
                depth += 1
            elif x.text in _CLOSE:
                depth -= 1
            elif depth == 0 and (x.text in ('=', ':', ':=') or x.text in _AUG):
                marks.append(i)
    if not marks:
        return (0, n, 'other')
    if len(marks) == 1 and s[marks[0]].text == '=' and 1 <= marks[0] < n - 1:
        # The right-hand side of a plain assignment runs before its target.
        return (marks[0] + 1, n, 'asg')
    if (marks == [1] and s[1].text in _AUG and n > 2 and s[0].kind == 'NAME'
            and s[0].text not in _KW):
        return (2, n, 'aug')


def _defs_info(P):
    bind = collections.Counter()
    allparams = set()
    for ll in P.lls:
        for nm in _precise_bound(ll):
            bind[nm] += 1
        if _is_def(ll):
            allparams |= _params(ll)
    mods = {}
    for ll in P.lls:
        if ll.indent != 0:
            continue
        tx = [x.text for x in ll.toks]
        if len(tx) == 2 and tx[0] == 'import' and tx[1] in _MODATTR:
            nm = tx[1]
            mname = tx[1]
        elif len(tx) == 4 and tx[0] == 'import' and tx[2] == 'as' and tx[1] in _MODATTR:
            nm = tx[3]
            mname = tx[1]
        else:
            continue
        if bind[nm] == 1 and nm not in allparams:
            mods[nm] = mname
    calls = set()
    for nm in _SAFE_BUILTINS:
        if bind[nm] == 0 and nm not in allparams:
            calls.add(nm)
    defcount = collections.Counter()
    for ll in P.lls:
        if ll.indent == 0 and _is_def(ll):
            dn = _def_name(ll)
            if dn:
                defcount[dn] += 1
    for nm, c in defcount.items():
        if c == 1 and bind[nm] == 1 and nm not in allparams:
            calls.add(nm)
    return calls, mods


def _sure_locals(P, f, k):
    lls = P.lls
    ind = lls[k].indent
    out = set()
    j = k - 1
    while j > f:
        lj = lls[j]
        if lj.indent < ind:
            break
        if lj.indent == ind:
            tj = lj.toks
            if (len(tj) >= 3 and tj[0].kind == 'NAME' and tj[0].text not in _KW
                    and tj[1].kind == 'OP' and tj[1].text == '='):
                out.add(tj[0].text)
        j -= 1
    return out


def _atom_ok(x, loads):
    if x.kind == 'NUMBER':
        return True
    if x.kind == 'STRING':
        return 'f' not in _str_prefix(x.text).lower()
    if x.kind == 'NAME':
        if x.text in ('True', 'False', 'None'):
            return True
        return x.text in loads and x.text not in _KW
    return False


def _mod_has(mods, alias, attr):
    if _DUNDER in attr:
        return False
    mname = mods.get(alias)
    if mname is None:
        return False
    names = _MODATTR.get(mname)
    return names is not None and attr in names


def _prefix_ok(pre, loads, calls, mods):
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
        if (x.kind == 'OP' and x.text in ('-', '+', '~')) or (x.kind == 'NAME' and x.text == 'not'):
            i += 1
            prev_unary = True
            continue
        if (x.kind == 'STRING' and nx is not None and nx.kind == 'OP' and nx.text == '.'
                and i + 3 < n and pre[i + 2].kind == 'NAME'
                and pre[i + 2].text in _STR_METHODS and pre[i + 3].kind == 'OP'
                and pre[i + 3].text == '(' and not prev_unary):
            pf = _str_prefix(x.text).lower()
            if 'f' not in pf and 'b' not in pf:
                depth += 1
                i += 4
                prev_unary = False
                continue
        if nx is not None and x.kind == 'NAME' and x.text not in _KW and nx.kind == 'OP':
            if nx.text == '(' and x.text in calls:
                depth += 1
                i += 2
                prev_unary = False
                continue
            if nx.text == '[' and x.text in loads:
                depth += 1
                i += 2
                prev_unary = False
                continue
            if (nx.text == '=' and i > 0 and pre[i - 1].kind == 'OP'
                    and pre[i - 1].text in ('(', ',')):
                i += 2
                prev_unary = False
                continue
            if (nx.text == '.' and x.text in mods and i + 3 < n
                    and pre[i + 2].kind == 'NAME' and pre[i + 3].kind == 'OP'
                    and pre[i + 3].text == '('
                    and _mod_has(mods, x.text, pre[i + 2].text)):
                depth += 1
                i += 4
                prev_unary = False
                continue
        if (nx is not None and nx.kind == 'OP'
                and (nx.text == ',' or nx.text in _REALOPS or (nx.text == ':' and depth > 0))
                and _atom_ok(x, loads)):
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
    total = len(lls)
    info = None
    for k in range(total - 1):
        ll = lls[k]
        t = ll.toks
        if len(t) < 3 or t[0].kind != 'NAME' or t[0].text in _KW:
            continue
        if t[1].kind != 'OP' or t[1].text != '=':
            continue
        y = t[0].text
        rest = t[2:]
        if not _rhs_ok(rest):
            continue
        n2 = lls[k + 1]
        if n2.indent != ll.indent:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]) or P.scope[k + 1] != f:
            continue
        s = n2.toks
        if any(x.kind == 'OP' and x.text == ';' for x in s):
            continue
        ypos = [i for i, x in enumerate(s) if x.kind == 'NAME' and x.text == y]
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
        rhs_cnt = sum(1 for x in rest if x.kind == 'NAME' and x.text == y)
        if body_cnt != 2 + rhs_cnt:
            continue
        params = _params(lls[f])
        reg = _region(s, n2)
        if reg is None:
            continue
        lo, hi, kind = reg
        if not (lo <= yi < hi):
            continue
        if kind == 'aug':
            if s[0].text == y or s[0].text not in (params | _sure_locals(P, f, k)):
                continue
        whole = (yi == lo and hi == lo + 1)
        if rhs_cnt:
            if y not in params or kind != 'ret' or not whole:
                continue
            if any(x.kind == 'NAME' and x.text in ('lambda', 'for') for x in rest):
                continue
        if yi + 1 < len(s) and s[yi + 1].kind == 'OP' and s[yi + 1].text in ('=', ':='):
            continue
        pre = s[lo:yi]
        if pre:
            if info is None:
                info = _defs_info(P)
            calls, mods = info
            loads = params | _sure_locals(P, f, k)
            if not _prefix_ok(pre, loads, calls | loads, mods):
                continue
        d_y = sum(1 for x in pre if x.kind == 'OP' and x.text in _OPEN)
        d = d_y
        ok = True
        for x in s[yi + 1:hi]:
            if x.kind == 'OP':
                if x.text in _OPEN:
                    d += 1
                elif x.text in _CLOSE:
                    d -= 1
            elif (x.kind == 'NAME' and x.text in ('if', 'for', 'async', 'yield', 'await')
                  and d <= d_y):
                ok = False
                break
        if not ok:
            continue
        etext = P.src[rest[0].start:rest[-1].end]
        nxt_dot = (yi + 1 < len(s) and s[yi + 1].kind == 'OP' and s[yi + 1].text == '.')
        if whole and kind in ('ret', 'asg'):
            new = etext
        elif whole and kind == 'aug' and not (rest[0].kind == 'OP' and rest[0].text == '*'):
            new = etext
        elif len(rest) == 1 and rest[0].kind in ('NAME', 'STRING'):
            new = etext
        elif len(rest) == 1 and rest[0].kind == 'NUMBER' and not nxt_dot:
            new = etext
        else:
            new = '(' + etext + ')'
        return [(ll.start, ll.end, ''), (s[yi].start, s[yi].end, new)]


# ---------------- temp inlined into an f-string field ----------------

def _fs_fields(text):
    # Replacement fields of a simple f-string: [(offset in token, field text)].
    pf = _str_prefix(text)
    if 'f' not in pf.lower():
        return
    body = text[len(pf):]
    q = 3 if body[:3] in ('"""', "'''") else 1
    if len(body) < 2 * q:
        return
    off = len(pf) + q
    inner = text[off:len(text) - q]
    fields = []
    i = 0
    n = len(inner)
    while i < n:
        c = inner[i]
        if c == '{':
            if inner.startswith('{{', i):
                i += 2
                continue
            j = inner.find('}', i + 1)
            if j < 0:
                return
            fld = inner[i + 1:j]
            if any(ch in fld for ch in '{\'"\\\n#'):
                return
            fields.append((off + i + 1, fld))
            i = j + 1
            continue
        if c == '}':
            if inner.startswith('}}', i):
                i += 2
                continue
            return
        i += 1
    return fields


def _fs_expr(fld):
    depth = 0
    for i, c in enumerate(fld):
        if c in '([':
            depth += 1
        elif c in ')]':
            depth -= 1
        elif depth == 0:
            if c == ':':
                return fld[:i]
            if c == '!' and not fld.startswith('!=', i):
                return fld[:i]
    return fld


def _t_ftemp(P):
    lls = P.lls
    total = len(lls)
    info = None
    for k in range(total - 1):
        ll = lls[k]
        t = ll.toks
        if len(t) < 3 or t[0].kind != 'NAME' or t[0].text in _KW:
            continue
        if t[1].kind != 'OP' or t[1].text != '=':
            continue
        y = t[0].text
        if _DUNDER in y:
            continue
        rest = t[2:]
        if not _rhs_ok(rest):
            continue
        if any(x.kind == 'STRING' or (x.kind == 'NAME' and x.text in ('lambda', 'yield', 'await'))
               for x in rest):
            continue
        etext = P.src[rest[0].start:rest[-1].end]
        if any(c in etext for c in '\'"\\{}#\n!:'):
            continue
        n2 = lls[k + 1]
        if n2.indent != ll.indent:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]) or P.scope[k + 1] != f:
            continue
        s = n2.toks
        if any(x.kind == 'OP' and x.text == ';' for x in s):
            continue
        ncount = 0
        fcount = 0
        bad = False
        for m in range(f, P.bend[f]):
            tm = lls[m].toks
            for x in tm:
                if x.kind == 'NAME':
                    if x.text in _INTROSPECT or x.text == _DIMP:
                        bad = True
                    if x.text == y:
                        ncount += 1
            fcount += _fstr_words(tm)[y]
        if bad or ncount != 1 or fcount != 1:
            continue
        found = None
        for si, x in enumerate(s):
            if x.kind != 'STRING' or 'f' not in _str_prefix(x.text).lower():
                continue
            if y not in _NAME_RE.findall(x.text):
                continue
            fields = _fs_fields(x.text)
            if not fields:
                break
            fo, fld = fields[0]
            ex = _fs_expr(fld)
            if ex.strip() != y:
                break
            found = (si, fo + len(ex) - len(ex.lstrip()))
            break
        if found is None:
            continue
        si, rel = found
        reg = _region(s, n2)
        if reg is None:
            continue
        lo, hi, kind = reg
        if kind == 'aug' or not (lo <= si < hi):
            continue
        pre = s[lo:si]
        if pre:
            if info is None:
                info = _defs_info(P)
            calls, mods = info
            loads = _params(lls[f]) | _sure_locals(P, f, k)
            if not _prefix_ok(pre, loads, calls | loads, mods):
                continue
        d_y = sum(1 for x in pre if x.kind == 'OP' and x.text in _OPEN)
        d = d_y
        ok = True
        for x in s[si + 1:hi]:
            if x.kind == 'OP':
                if x.text in _OPEN:
                    d += 1
                elif x.text in _CLOSE:
                    d -= 1
            elif (x.kind == 'NAME' and x.text in ('if', 'for', 'async', 'yield', 'await')
                  and d <= d_y):
                ok = False
                break
        if not ok:
            continue
        pos = s[si].start + rel
        if P.src[pos:pos + len(y)] != y:
            continue
        return [(ll.start, ll.end, ''), (pos, pos + len(y), '(' + etext + ')')]


# ---------------- literal-valued names used once ----------------

def _lit_rhs(rest):
    # None: not a plain immutable literal; otherwise whether it needs parens.
    if not rest:
        return
    if all(x.kind == 'STRING' for x in rest):
        if any('f' in _str_prefix(x.text).lower() for x in rest):
            return
        return len(rest) > 1
    if len(rest) == 1:
        x = rest[0]
        if x.kind == 'NUMBER':
            return False
        if x.kind == 'NAME' and x.text in ('True', 'False', 'None'):
            return False
        return
    if (len(rest) == 2 and rest[0].kind == 'OP' and rest[0].text in ('-', '+')
            and rest[1].kind == 'NUMBER'):
        return True


def _t_litvar(P):
    # `y = <literal>` at function-body level (or module level), y read exactly
    # once later and never rebound: evaluating a literal has no effects and
    # cannot fail, so the literal can replace that single read.
    lls = P.lls
    total = len(lls)
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) < 3 or t[0].kind != 'NAME' or t[0].text in _KW:
            continue
        if t[1].kind != 'OP' or t[1].text != '=':
            continue
        rest = t[2:]
        par = _lit_rhs(rest)
        if par is None:
            continue
        y = t[0].text
        if _DUNDER in y:
            continue
        f = P.scope[k]
        if f >= 0:
            if not _is_def(lls[f]) or f + 1 >= total:
                continue
            if lls[f + 1].indent != ll.indent:
                continue
            j = k - 1
            while j > f and lls[j].indent >= ll.indent:
                j -= 1
            if j != f:
                continue
            lo, hi = f, P.bend[f]
            risky = _INTROSPECT
        else:
            if ll.indent != 0:
                continue
            lo, hi = 0, total
            risky = _INTROSPECT | _IMPORT_RISK
        cnt = 0
        bad = False
        use = None
        for m in range(lo, hi):
            tm = lls[m].toks
            for idx, x in enumerate(tm):
                if x.kind != 'NAME':
                    continue
                if x.text in risky or x.text == _DIMP:
                    bad = True
                if x.text == y:
                    cnt += 1
                    if m != k:
                        use = (m, idx)
            if _fstr_words(tm)[y]:
                bad = True
        if bad or cnt != 2 or use is None:
            continue
        m, ui = use
        if m <= k:
            continue
        s = lls[m].toks
        if s[0].kind == 'NAME' and _head_word(lls[m]) in ('def', 'class'):
            continue
        if s[0].kind == 'OP' and s[0].text == '@':
            continue
        pv = s[ui - 1] if ui > 0 else None
        nx = s[ui + 1] if ui + 1 < len(s) else None
        if pv is not None and pv.kind in ('OP', 'NAME') and pv.text in _BIND_PREV:
            continue
        if (nx is not None and nx.kind in ('OP', 'NAME')
                and (nx.text in ('=', ':=', 'is') or nx.text in _AUG)):
            continue
        if y in _precise_bound(lls[m]):
            continue
        etext = P.src[rest[0].start:rest[-1].end]
        if '\n' in etext:
            continue
        if nx is not None and nx.kind == 'OP' and nx.text in ('.', '(', '['):
            par = True
        new = '(' + etext + ')' if par else etext
        return [(s[ui].start, s[ui].end, new), _drop(P, k, k + 1)]


# ---------------- small removals ----------------

def _try_has_except(P, k):
    lls = P.lls
    ind = lls[k].indent
    j = k - 1
    while j >= 0:
        lj = lls[j]
        if lj.indent < ind:
            return False
        if lj.indent == ind:
            w = lj.toks[0].text
            if w == 'except':
                return True
            if w != 'else':
                return False
        j -= 1
    return False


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
        elif tx == ['finally', ':', 'pass']:
            if _try_has_except(P, k):
                return [(ll.start, ll.end, '')]
        elif tx == ['finally', ':'] and P.bend[k] == k + 2:
            if ([x.text for x in lls[k + 1].toks] == ['pass']
                    and _try_has_except(P, k)):
                return [(ll.start, lls[k + 1].end, '')]


def _t_retnone(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if (len(t) == 2 and t[0].kind == 'NAME' and t[0].text == 'return'
                and t[1].kind == 'NAME' and t[1].text == 'None'):
            f = P.scope[k]
            if f >= 0 and _is_def(lls[f]):
                return [(t[0].end, t[1].end, '')]
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) == 1 and t[0].kind == 'NAME' and t[0].text == 'return':
            f = P.scope[k]
            if f < 0 or not _is_def(lls[f]):
                continue
            if P.bend[f] != k + 1 or f + 1 >= len(lls):
                continue
            if lls[f + 1].indent != ll.indent:
                continue
            if not any(m != k for m in _siblings(P, k)):
                continue
            return [(ll.start, ll.end, '')]


def _lit_stmt(t):
    if all(x.kind == 'STRING' for x in t):
        return all('f' not in _str_prefix(x.text).lower() for x in t)
    if len(t) != 1:
        return False
    x = t[0]
    if x.kind == 'NUMBER':
        return True
    if x.kind == 'NAME':
        return x.text in ('True', 'False', 'None')
    return x.kind == 'OP' and x.text == '...'


def _t_deadexpr(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or not _lit_stmt(t):
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        if t[0].kind == 'STRING' and k == f + 1:
            continue
        if any(m != k for m in _siblings(P, k)):
            return [(ll.start, ll.end, '')]
        return [(t[0].start, t[-1].end, 'pass')]


def _t_continue(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) != 1 or t[0].kind != 'NAME' or t[0].text != 'continue':
            continue
        ind = ll.indent
        j = k - 1
        while j >= 0 and lls[j].indent >= ind:
            j -= 1
        if j < 0 or not _is_header(lls[j]):
            continue
        if _head_word(lls[j]) not in ('for', 'while'):
            continue
        if lls[j + 1].indent != ind or P.bend[j] != k + 1:
            continue
        if not any(m != k for m in _siblings(P, k)):
            continue
        return [(ll.start, ll.end, '')]


def _func_names(P, f):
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


def _hashable_lit(x):
    if x.kind == 'NUMBER':
        return True
    if x.kind == 'STRING':
        return 'f' not in _str_prefix(x.text).lower()
    return x.kind == 'NAME' and x.text in ('True', 'False', 'None')


def _pure(toks, safe, d=0):
    if not toks or d > 20:
        return False
    if len(toks) == 1:
        x = toks[0]
        if x.kind == 'NAME':
            return x.text in safe or x.text in ('True', 'False', 'None')
        if x.kind == 'NUMBER':
            return True
        if x.kind == 'STRING':
            return 'f' not in _str_prefix(x.text).lower()
        return x.kind == 'OP' and x.text == '...'
    if all(x.kind == 'STRING' for x in toks):
        return all('f' not in _str_prefix(x.text).lower() for x in toks)
    ok, v = _ceval(toks)
    if ok:
        return True
    parts = _split_top(toks)
    if len(parts) > 1:
        if not parts[-1]:
            parts = parts[:-1]
        return all(p and _pure(p, safe, d + 1) for p in parts)
    first = toks[0]
    if first.kind == 'OP' and first.text in ('(', '[') and _match(toks, 0) == len(toks) - 1:
        inner = toks[1:-1]
        if not inner:
            return True
        parts = _split_top(inner)
        if len(parts) > 1 and not parts[-1]:
            parts = parts[:-1]
        return all(p and _pure(p, safe, d + 1) for p in parts)
    if first.kind == 'OP' and first.text == '{' and _match(toks, 0) == len(toks) - 1:
        # dict / set display whose keys (elements) are hashable literals
        inner = toks[1:-1]
        if not inner:
            return True
        parts = _split_top(inner)
        if len(parts) > 1 and not parts[-1]:
            parts = parts[:-1]
        for p in parts:
            if not p:
                return False
            ci = None
            depth = 0
            for i, x in enumerate(p):
                if x.kind == 'OP':
                    if x.text in _OPEN:
                        depth += 1
                    elif x.text in _CLOSE:
                        depth -= 1
                    elif x.text == ':' and depth == 0:
                        ci = i
                        break
            key = p if ci is None else p[:ci]
            if len(key) != 1 or not _hashable_lit(key[0]):
                return False
            if ci is not None and not _pure(p[ci + 1:], safe, d + 1):
                return False
        return True
    return False


def _t_deadstore(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) < 3 or ll.indent == 0:
            continue
        if t[0].kind != 'NAME' or t[0].text in _KW:
            continue
        if t[1].kind != 'OP' or t[1].text != '=':
            continue
        rest = t[2:]
        if not _rhs_ok(rest):
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        y = t[0].text
        cnt, bad, asn = _func_names(P, f)
        if bad or cnt[y] != 1:
            continue
        if not _pure(rest, ((_params(lls[f]) | _sure_locals(P, f, k)) - asn)):
            continue
        return [_drop(P, k, k + 1)]


def _t_overwrite(P):
    # `y = <pure>` immediately followed by `y = <rhs that never reads y>` in
    # the same block: the first value is never observed.
    lls = P.lls
    total = len(lls)
    for k in range(total - 1):
        ll = lls[k]
        t = ll.toks
        if len(t) < 3 or ll.indent == 0:
            continue
        if t[0].kind != 'NAME' or t[0].text in _KW:
            continue
        if t[1].kind != 'OP' or t[1].text != '=':
            continue
        rest = t[2:]
        if not _rhs_ok(rest):
            continue
        n2 = lls[k + 1]
        if n2.indent != ll.indent:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]) or P.scope[k + 1] != f:
            continue
        s = n2.toks
        if len(s) < 3 or s[0].kind != 'NAME' or s[0].text != t[0].text:
            continue
        if s[1].kind != 'OP' or s[1].text != '=':
            continue
        srest = s[2:]
        if not _rhs_ok(srest):
            continue
        y = t[0].text
        if any(x.kind == 'NAME' and x.text == y for x in srest):
            continue
        if _fstr_words(srest)[y]:
            continue
        cnt, bad, asn = _func_names(P, f)
        if bad:
            continue
        risky = False
        for m in range(f + 1, P.bend[f]):
            for x in lls[m].toks:
                if x.kind == 'NAME' and x.text in _OVERWRITE_RISK:
                    risky = True
        if risky:
            continue
        if not _pure(rest, ((_params(lls[f]) | _sure_locals(P, f, k)) - asn)):
            continue
        return [_drop(P, k, k + 1)]


def _t_selfassign(P):
    # `x = x` where x is surely bound (a parameter, or assigned earlier in the
    # same block) and the function never deletes names: a no-op.
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if len(t) != 3 or t[0].kind != 'NAME' or t[2].kind != 'NAME':
            continue
        if t[1].kind != 'OP' or t[1].text != '=' or t[0].text != t[2].text:
            continue
        y = t[0].text
        if y in _KW or _DUNDER in y:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        cnt, bad, asn = _func_names(P, f)
        if bad:
            continue
        if y not in (_params(lls[f]) | _sure_locals(P, f, k)):
            continue
        return [_drop(P, k, k + 1)]


def _simple_params(toks):
    for x in toks:
        if x.kind == 'OP' and x.text in _OPEN:
            return False
    parts = _split_top(toks)
    if parts and not parts[-1]:
        parts = parts[:-1]
    for p in parts:
        if not p:
            return False
        tx = [x.text for x in p]
        kinds = [x.kind for x in p]
        if tx == ['*'] or tx == ['/']:
            continue
        if len(p) == 2 and tx[0] in ('*', '**') and kinds[1] == 'NAME':
            continue
        if len(p) == 1 and kinds[0] == 'NAME' and tx[0] not in _KW:
            continue
        if len(p) == 3 and kinds[0] == 'NAME' and tx[1] == '=':
            dv = p[2]
            if dv.kind == 'NUMBER' or (dv.kind == 'NAME' and dv.text in ('True', 'False', 'None')):
                continue
            if dv.kind == 'STRING' and 'f' not in _str_prefix(dv.text).lower():
                continue
        return False
    return True


def _t_deadfunc(P):
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 5 or not _is_header(ll):
            continue
        if t[0].kind != 'NAME' or t[0].text != 'def' or t[1].kind != 'NAME':
            continue
        if t[2].text != '(' or t[-2].text != ')' or _match(t, 2) != len(t) - 2:
            continue
        if k > 0 and lls[k - 1].toks[0].text == '@':
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        if not _simple_params(list(t[3:-2])):
            continue
        name = t[1].text
        cnt, bad, asn = _func_names(P, f)
        if bad or cnt[name] != 1:
            continue
        return [_drop(P, k, P.bend[k])]


# ---------------- constant folding ----------------

def _try_fold(toks):
    # _fold_worth is False for an empty token list.
    if not _fold_worth(toks):
        return
    ok, v = _ceval(toks)
    if not ok:
        return
    return (toks[0].start, toks[-1].end, _fmt2(v))


def _t_cfold(P):
    for ll in P.lls:
        t = ll.toks
        n = len(t)
        if any(x.kind == 'OP' and x.text == ';' for x in t):
            continue
        spans = []
        h = t[0]
        if h.kind == 'NAME' and h.text == 'return':
            if n > 1:
                spans.append((1, n))
        elif h.kind == 'NAME' and h.text in ('if', 'elif', 'while'):
            ci = _cond_split(t)
            if ci is not None and ci > 1:
                spans.append((1, ci))
        elif (n > 2 and h.kind == 'NAME' and h.text not in _KW and t[1].kind == 'OP'
              and (t[1].text == '=' or t[1].text in _AUG) and _rhs_ok(t[2:])):
            spans.append((2, n))
        for i in range(n):
            x = t[i]
            if x.kind == 'OP' and x.text in _OPEN:
                j = _match(t, i)
                if j is not None and j > i + 1:
                    spans.append((i + 1, j))
        for a, b in spans:
            e = _try_fold(t[a:b])
            if e is not None:
                return [e]


def _calc(x, op, y):
    try:
        xs = isinstance(x, str)
        ys = isinstance(y, str)
        if xs or ys:
            if op == '+' and xs and ys:
                r = x + y
            elif op == '*' and xs != ys:
                if xs:
                    s, c = x, y
                else:
                    s, c = y, x
                if not isinstance(c, int) or c < 0 or c > 1000:
                    return
                r = s * c
            else:
                return
            if len(r) > 200:
                return
            return r
        if op == '<':
            return x < y
        if op == '>':
            return x > y
        if op == '<=':
            return x <= y
        if op == '>=':
            return x >= y
        if op == '==':
            return x == y
        if op == '!=':
            return x != y
        if op == '+':
            r = x + y
        elif op == '-':
            r = x - y
        elif op == '*':
            r = x * y
        elif op in ('/', '//', '%'):
            if y == 0:
                return
            if op == '/':
                r = x / y
            elif op == '//':
                r = x // y
            else:
                r = x % y
        elif op == '**':
            if isinstance(x, int) and isinstance(y, int):
                if y > 64 or x.bit_length() * y > 64:
                    return
            r = x ** y
        else:
            return
    except (ArithmeticError, ValueError, TypeError):
        return
    if isinstance(r, bool):
        return
    if isinstance(r, float):
        if not math.isfinite(r):
            return
        return r
    if isinstance(r, int):
        if abs(r) >= 2 ** 64:
            return
        return r


def _fmt(r):
    # Results are bool/int/float/str, whose repr is their source form.
    return repr(r)


def _prev_ok(p, o):
    if p is None:
        return True
    if p.kind in ('OP', 'NAME') and p.text in _ARITH_PREV:
        return True
    if p.kind != 'OP':
        return False
    if p.text in ('**', '~'):
        return o == '**'
    if p.text in ('-', '+') and o in ('//', '%'):
        return False
    pp = _BPREC.get(p.text)
    if pp is None:
        return False
    return pp < _BPREC[o]


def _next_ok(n, o):
    if n is None:
        return True
    if n.kind in ('OP', 'NAME') and n.text in _ARITH_NEXT:
        return True
    if n.kind != 'OP':
        return False
    np_ = _BPREC.get(n.text)
    if np_ is None or n.text == '**':
        return False
    return np_ <= _BPREC[o]


def _t_fold(P):
    for ll in P.lls:
        t = ll.toks
        nt = len(t)
        for i in range(nt - 2):
            a, o, b = t[i], t[i + 1], t[i + 2]
            if o.kind != 'OP':
                continue
            if a.kind not in ('NUMBER', 'STRING') or b.kind not in ('NUMBER', 'STRING'):
                continue
            op = o.text
            if op not in _FOLDOPS and op not in _CMPOPS:
                continue
            x = _lit(a)
            y = _lit(b)
            if x is None or y is None:
                continue
            p = t[i - 1] if i > 0 else None
            n = t[i + 3] if i + 3 < nt else None
            if op in _CMPOPS:
                if isinstance(x, str) or isinstance(y, str):
                    continue
                if p is not None and not (p.kind in ('OP', 'NAME') and p.text in _CMP_PREV):
                    continue
                if n is not None and not (n.kind in ('OP', 'NAME') and n.text in _CMP_NEXT):
                    continue
            else:
                if not _prev_ok(p, op) or not _next_ok(n, op):
                    continue
            r = _calc(x, op, y)
            if r is None:
                continue
            return [(a.start, b.end, _fmt(r))]


# ---------------- extra safe removals ----------------

def _t_assert(P):
    # `assert <truthy constant>[, msg]` never fails and never evaluates msg.
    lls = P.lls
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 2:
            continue
        if t[0].kind != 'NAME' or t[0].text != 'assert':
            continue
        if any(x.kind == 'OP' and x.text in (';', ':=') for x in t):
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        parts = _split_top(list(t[1:]))
        if not parts[0] or len(parts) > 2:
            continue
        if _cond_val(parts[0]) is not True:
            continue
        if not _seg_ok(P, f, [k]):
            continue
        return [_drop(P, k, k + 1)]


def _t_forempty(P):
    # `for x in ()/[]/{}/'':` with no else clause never runs its body.
    lls = P.lls
    total = len(lls)
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) < 5 or not _is_header(ll):
            continue
        if t[0].kind != 'NAME' or t[0].text != 'for':
            continue
        bk = P.bend[k]
        if bk == k + 1:
            continue
        depth = 0
        ii = None
        for i in range(1, len(t)):
            x = t[i]
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
            elif x.kind == 'NAME' and x.text == 'in' and depth == 0:
                ii = i
                break
        if ii is None or ii < 2:
            continue
        it = t[ii + 1:-1]
        tx = [x.text for x in it]
        empty = (len(it) == 2 and it[0].kind == 'OP'
                 and tx in (['(', ')'], ['[', ']'], ['{', '}']))
        if not empty and len(it) == 1 and it[0].kind == 'STRING':
            empty = _lit(it[0]) == ''
        if not empty:
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        if bk < total and lls[bk].indent == ll.indent and lls[bk].toks[0].text == 'else':
            continue
        if not _seg_ok(P, f, list(range(k, bk))):
            continue
        return [_drop(P, k, bk)]


def _bound_names(P):
    bound = set()
    for ll in P.lls:
        bound |= _precise_bound(ll)
        if _is_def(ll):
            bound |= _params(ll)
    return bound


def _t_reraise(P):
    # `try: BODY` with exactly one handler `except [BuiltinExc]: raise` and no
    # else/finally re-raises whatever it catches: keep BODY only.
    lls = P.lls
    total = len(lls)
    bound = None
    for k, ll in enumerate(lls):
        t = ll.toks
        if ll.indent == 0 or len(t) != 2:
            continue
        if t[0].kind != 'NAME' or t[0].text != 'try' or t[1].text != ':':
            continue
        f = P.scope[k]
        if f < 0 or not _is_def(lls[f]):
            continue
        bk = P.bend[k]
        if bk == k + 1 or bk >= total:
            continue
        e = lls[bk]
        if e.indent != ll.indent:
            continue
        et = e.toks
        tx = [x.text for x in et]
        if not tx or tx[0] != 'except' or et[0].kind != 'NAME':
            continue
        if tx[-1] == ':' and _is_header(e):
            head = et[:-1]
            if P.bend[bk] != bk + 2:
                continue
            rl = lls[bk + 1]
            if len(rl.toks) != 1 or rl.toks[0].kind != 'NAME' or rl.toks[0].text != 'raise':
                continue
            eb = bk + 2
        elif len(et) >= 3 and tx[-2:] == [':', 'raise'] and et[-1].kind == 'NAME':
            head = et[:-2]
            if P.bend[bk] != bk + 1:
                continue
            eb = bk + 1
        else:
            continue
        if len(head) == 1:
            pass
        elif len(head) == 2 and head[1].kind == 'NAME' and head[1].text in _EXC_NAMES:
            if bound is None:
                bound = _bound_names(P)
            if head[1].text in bound:
                continue
        else:
            continue
        if eb < total and lls[eb].indent == ll.indent and lls[eb].toks[0].text in _CLAUSES:
            continue
        delta = lls[k + 1].indent - ll.indent
        edits = [(ll.start, lls[k + 1].start, '')]
        if not _dedent(P, k + 1, bk, delta, edits):
            continue
        edits.append((e.start, lls[eb - 1].end, ''))
        return edits


def _t_notnot(P):
    # In an if/elif/while test only truthiness matters: `not not X` -> `X`.
    for ll in P.lls:
        t = ll.toks
        if len(t) < 5 or t[0].kind != 'NAME' or t[0].text not in ('if', 'elif', 'while'):
            continue
        if not (t[1].kind == 'NAME' and t[1].text == 'not'
                and t[2].kind == 'NAME' and t[2].text == 'not'):
            continue
        ci = _cond_split(t)
        if ci is None or ci < 4:
            continue
        rest = t[3:ci]
        depth = 0
        ok = True
        for x in rest:
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
                elif depth == 0 and x.text in (',', ':=', ';'):
                    ok = False
                    break
            elif (x.kind == 'NAME' and depth == 0
                  and x.text in ('and', 'or', 'if', 'else', 'lambda', 'for')):
                ok = False
                break
        if not ok:
            continue
        return [(t[1].start, t[3].start, '')]


def _t_ternary(P):
    # `return A if <const> else B` / `x = A if <const> else B` -> keep one arm.
    for ll in P.lls:
        t = ll.toks
        n = len(t)
        if any(x.kind == 'OP' and x.text == ';' for x in t):
            continue
        h = t[0]
        if h.kind == 'NAME' and h.text == 'return':
            lo = 1
        elif (n > 2 and h.kind == 'NAME' and h.text not in _KW and t[1].kind == 'OP'
              and t[1].text == '='):
            lo = 2
        else:
            continue
        span = list(t[lo:])
        if len(span) < 5 or not _rhs_ok(span):
            continue
        depth = 0
        ifs = []
        elses = []
        bad = False
        for i, x in enumerate(span):
            if x.kind == 'OP':
                if x.text in _OPEN:
                    depth += 1
                elif x.text in _CLOSE:
                    depth -= 1
                elif depth == 0 and (x.text == ',' or i == 0 and x.text in ('*', '**')):
                    bad = True
            elif x.kind == 'NAME' and depth == 0:
                if x.text == 'if':
                    ifs.append(i)
                elif x.text == 'else':
                    elses.append(i)
                elif x.text in ('lambda', 'for', 'async'):
                    bad = True
        if bad or len(ifs) != 1 or len(elses) != 1:
            continue
        a = ifs[0]
        c = elses[0]
        if not (0 < a and a + 1 < c and c < len(span) - 1):
            continue
        val = _cond_val(span[a + 1:c])
        if val is None:
            continue
        keep = span[:a] if val else span[c + 1:]
        new = P.src[keep[0].start:keep[-1].end]
        return [(span[0].start, span[-1].end, new)]


def _t_boolsimp(P):
    # In an if/elif/while test only truthiness matters: drop constant-truthy
    # operands of a pure `and` chain and constant-falsy operands of a pure
    # `or` chain (`x and True` -> `x`, `False or x` -> `x`).
    for ll in P.lls:
        t = ll.toks
        if len(t) < 5 or t[0].kind != 'NAME' or t[0].text not in ('if', 'elif', 'while'):
            continue
        ci = _cond_split(t)
        if ci is None or ci < 4:
            continue
        cond = list(t[1:ci])
        if not _bool_shape_ok(cond):
            continue
        ors = _top_split(cond, 'or')
        ands = _top_split(cond, 'and')
        if len(ors) > 1 and len(ands) > 1:
            continue
        if len(ors) > 1:
            parts, word, drop = ors, ' or ', False
        elif len(ands) > 1:
            parts, word, drop = ands, ' and ', True
        else:
            continue
        if any(not p for p in parts):
            continue
        keep = []
        removed = False
        for p in parts:
            v = _plain_val(p)
            if v is not None and v == drop:
                removed = True
            else:
                keep.append(p)
        if not removed or not keep:
            continue
        new = word.join(P.src[p[0].start:p[-1].end] for p in keep)
        return [(cond[0].start, cond[-1].end, new)]


_TRANSFORMS = (_t_imports, _t_dupimport, _t_unreach, _t_const, _t_retnone, _t_pass,
               _t_deadexpr, _t_continue, _t_deadstore, _t_overwrite, _t_deadfunc,
               _t_selfassign, _t_temp, _t_ftemp, _t_litvar, _t_cfold, _t_fold,
               _t_assert, _t_forempty, _t_reraise, _t_notnot, _t_ternary,
               _t_boolsimp)


def _step(src):
    P = _parse(src)
    for fn in _TRANSFORMS:
        # A transform that fails, or whose result no longer tokenizes, is
        # skipped so the remaining transforms still get their chance.
        try:
            edits = fn(P)
            if not edits:
                continue
            out = _apply(src, edits)
            if out == src:
                continue
            _parse(out)
        except Exception:
            continue
        return out


def shrink_code(code: str) -> str:
    if not isinstance(code, str):
        return code
    cur = code
    try:
        for _ in range(2000):
            nxt = _step(cur)
            if nxt is None or nxt == cur:
                break
            cur = nxt
    except Exception:
        pass
    # cur differs from code only when some step changed the text.
    return cur
```

上一版沒有通過，原因如下：
- 題庫：可縮短的 24 段只縮短了 21 段，門檻是 22 段

更早幾次也被擋過的原因（別再犯）：
- 題庫：可縮短的 24 段只縮短了 20 段，門檻是 22 段
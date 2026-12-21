"""有狀態的契約（KIND = "machine"）：驗一連串操作，而不只是一次呼叫。

工匠寫的不是一個類別，而是一組函式，狀態用一般資料（dict、list、數字）傳進傳出：

    start(<起始設定>)            -> 狀態
    <指令>(狀態, <指令參數>)     -> (新狀態, 回傳值)     例如 offer(state, amount)
    <查詢>(狀態)                -> 值                   例如 stage(state)

裁判每次把狀態的複本交給函式，所以函式改不到裁判手上的狀態；指令丟出契約允許的錯時，
狀態就留在原地。每做一步，裁判用全部查詢看一次狀態，契約的規則就檢查這一步：
做之前看到什麼、做了什麼、回傳什麼、做之後看到什麼。

這支檔案不用相對引入：瓦沙克的子程序直接用檔案路徑載入它。
"""
import ast
import copy

FIELDS = ("NAME", "SIGNATURE", "DESCRIPTION", "RULES", "INIT", "COMMANDS", "QUERIES", "EXAMPLES")
START = "start"
DEFAULT_MAX_STEPS = 20

# Built-in rules: 每份有狀態的契約都有，不用逐份寫
CLAUSES = [
    ("M1", "Commands may raise only declared exceptions; queries and start must not raise"),
    ("M2", "The same initial state and operations must give the same result at every step"),
    ("M3", "Return types must match the function signatures"),
]


class Broken(Exception):
    """實作違反了操作的基本格式（不是規則問題）。訊息會原樣出現在反例裡。"""

    def __init__(self, message, identity):
        super().__init__(message)
        self.identity = identity


def is_machine(mod):
    return getattr(mod, "KIND", None) == "machine"


# ---------------------------------------------------------------- 框架契約
# 有狀態的契約可以附一段框架（FRAME，契約檔裡的一段程式碼字串，跟契約一起封印）。
# 框架負責的規則由框架保證，工匠只寫 HOOKS 列的小函式；判題時把小函式和框架接成一份實作，
# 再照契約的規則和範例判。小函式必須是純函式（安德雷斐斯另外檢查）。

FRAMED_FIELDS = ("FRAME", "HOOKS", "FRAME_TEXT")


def is_framed(mod):
    return is_machine(mod) and getattr(mod, "FRAME", None) is not None


def hook_names(mod):
    names = []
    for line in mod.HOOKS.splitlines():
        line = line.strip()
        if line.startswith("def "):
            names.append(line[4:].split("(")[0].strip())
    return names


def compose(mod, hook_code):
    """工匠的小函式在前，契約附的框架在後：框架的名稱一定是框架自己的版本。"""
    return hook_code.rstrip() + "\n\n\n# ---- 以下是契約附的框架（跟契約一起封印）----\n" + mod.FRAME.strip() + "\n"


def function_names(mod):
    return [START] + list(mod.COMMANDS) + list(mod.QUERIES)


def allowed_errors(mod, op):
    return tuple(getattr(mod, "ALLOWED_ERRORS", {}).get(op, ()))


def max_steps(mod):
    return int(getattr(mod, "MAX_STEPS", DEFAULT_MAX_STEPS))


# ---------------------------------------------------------------- Input domains

def _is_finite(domain):
    return type(domain) in (range, tuple)


def _same_value(a, b):
    """Keep True distinct from 1, also inside compound finite values."""
    if type(a) is not type(b):
        return False
    if isinstance(a, (tuple, list)):
        return len(a) == len(b) and all(_same_value(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return len(a) == len(b) and all(
            any(_same_value(k, j) and _same_value(v, w) for j, w in b.items()) for k, v in a.items()
        )
    return a == b


def _member(domain, value):
    if type(domain) is range:
        return type(value) is int and value in domain
    return any(_same_value(value, allowed) for allowed in domain)


def _matches_finite(fields, values):
    return isinstance(values, dict) and values.keys() == fields.keys() and all(
        not _is_finite(domain) or _member(domain, values[name]) for name, domain in fields.items()
    )


def _arguments_strategy(fields):
    from hypothesis import strategies as st

    def strategy(domain):
        if not _is_finite(domain):
            return domain
        if not domain:
            raise ValueError("a declared finite input domain cannot be empty")
        if type(domain) is range:
            # Reuse the ordinary integer strategy for contiguous ranges, without expanding the range.
            if domain.step == 1:
                return st.integers(domain.start, domain.stop - 1)
            return st.integers(0, len(domain) - 1).map(domain.__getitem__)
        return st.sampled_from(domain)

    return st.fixed_dictionaries({name: strategy(domain) for name, domain in fields.items()})


def _finite_schemas(mod):
    schemas = {None: mod.INIT, **mod.COMMANDS}
    return {name: fields for name, fields in schemas.items() if any(map(_is_finite, fields.values()))}


def validate_finite_examples(mod):
    """An example cannot introduce a value outside an explicitly declared domain."""
    exact = _finite_schemas(mod)
    if not exact:
        return
    for fields in exact.values():
        if any(_is_finite(domain) and not domain for domain in fields.values()):
            raise ValueError("a declared finite input domain cannot be empty")
    for i, example in enumerate(mod.EXAMPLES, 1):
        calls = [(None, example["init"]), *((op, args) for op, args, *_ in example["steps"])]
        for name, args in calls:
            if name in exact and not _matches_finite(exact[name], args):
                raise ValueError(f"example {i}: input outside the declared finite domain for {name or START}")


def valid_input(mod, case):
    """Check call shape even when no finite domain is declared."""
    if (not isinstance(case, dict) or set(case) != {"init", "ops"}
            or not isinstance(case["ops"], (tuple, list))
            or not _matches_finite(mod.INIT, case["init"])):
        return False
    for action in case["ops"]:
        if (not isinstance(action, (tuple, list)) or len(action) != 2
                or not isinstance(action[0], str) or action[0] not in mod.COMMANDS
                or not _matches_finite(mod.COMMANDS[action[0]], action[1])):
            return False
    return True


def filter_finite_inputs(mod, cases):
    """Discard stale replay or proposed cases outside explicitly declared domains."""
    return [case for case in cases if valid_input(mod, case)]


def deep_input_policy(mod):
    """Check declared dimensions exactly; use samples only for legacy dimensions."""
    validate_finite_examples(mod)
    sample = None

    def accepts(command, args):
        nonlocal sample
        fields = mod.INIT if command is None else mod.COMMANDS.get(command)
        if fields is None or not _matches_finite(fields, args):
            return False
        legacy = tuple(name for name, domain in fields.items() if not _is_finite(domain))
        if not legacy:
            return True
        if sample is None:
            sample = sample_pool(mod)
        rows = sample["init"] if command is None else sample["commands"][command]
        # Keep the joint sample restriction for fields whose Hypothesis strategy has no membership API.
        return any(all(args[name] == row[name] for name in legacy) for row in rows)

    return accepts


# ---------------------------------------------------------------- 執行一串操作

def make_runner(mod, funcs):
    """funcs：名稱 → 工匠的函式。回傳 run(init, ops) → 軌跡。"""
    queries = list(mod.QUERIES)

    def observe(state, where, operation):
        seen = {}
        for q in queries:
            try:
                seen[q] = copy.deepcopy(funcs[q](copy.deepcopy(state)))
            except Exception as e:
                raise Broken(f"{where}: query {q} raised {type(e).__name__}: {e}",
                             ("query", repr(operation), q, type(e), str(e)))
        return seen

    def run(init, ops):
        try:
            state = funcs[START](**copy.deepcopy(init))
        except Exception as e:
            raise Broken(f"start raised {type(e).__name__}: {e}", ("start", type(e), str(e)))
        trace = {"start": observe(state, "After start", None), "steps": []}
        for k, (op, args) in enumerate(ops, 1):
            where = f"After step {k} ({op})"
            error = None
            try:
                answer = funcs[op](copy.deepcopy(state), **copy.deepcopy(args))
            except Exception as e:
                if type(e).__name__ not in allowed_errors(mod, op):
                    raise Broken(f"Step {k}: {op}({_args(args)}) raised {type(e).__name__}: {e}",
                                 ("command", op, repr(args), type(e), str(e)))
                error, result = type(e).__name__, None
            else:
                if not (isinstance(answer, tuple) and len(answer) == 2):
                    raise Broken(f"Step {k}: {op} must return (new_state, result)",
                                 ("return", op, repr(args), type(answer)))
                state, result = answer
            # The trace owns its observations before another query, step or M2
            # run can mutate a container returned by the implementation.
            trace["steps"].append({"op": op, "args": args, "result": copy.deepcopy(result), "error": error,
                                   "after": observe(state, where, (op, args))})
        return trace

    return run


def steps_of(init, trace):
    """把軌跡攤成規則看的每一步：index、op、args、result、error、before、after、init。"""
    before = trace["start"]
    out = []
    for k, s in enumerate(trace["steps"], 1):
        out.append({"index": k, "op": s["op"], "args": s["args"], "result": s["result"],
                    "error": s["error"], "before": before, "after": s["after"], "init": init})
        before = s["after"]
    return out


def _args(args):
    return ", ".join(f"{k}={v!r}" for k, v in args.items())


def show_ops(init, ops):
    return f"start({_args(init)})" + "".join(f" → {op}({_args(a)})" for op, a in ops)


# ---------------------------------------------------------------- 範例

def example_input(ex):
    return {"init": ex["init"], "ops": [(op, args) for op, args, _r, _a in ex["steps"]]}


def example_trace(ex):
    steps = []
    for op, args, result, after in ex["steps"]:
        raised = isinstance(result, dict) and set(result) == {"raises"}
        steps.append({"op": op, "args": args, "result": None if raised else result,
                      "error": result["raises"] if raised else None, "after": after})
    return {"start": ex["start"], "steps": steps}


# ---------------------------------------------------------------- 規則

def _signatures(mod):
    """從 SIGNATURE 讀出每個函式的回傳型別標註（看不懂就略過）。"""
    out = {}
    for line in mod.SIGNATURE.splitlines():
        line = line.strip()
        if not line.startswith("def "):
            continue
        try:
            node = ast.parse(line.rstrip(":") + ": pass").body[0]
        except SyntaxError:
            continue
        out[node.name] = node.returns
    return out


def type_checks(mod, type_check):
    """名稱 → 回傳值的型別檢查。指令的簽名寫成 tuple[狀態, 回傳型別] 時，只檢查回傳型別那一半。"""
    checks = {}
    if type_check is None:
        return checks
    for name, ann in _signatures(mod).items():
        if ann is None:
            continue
        if name in mod.COMMANDS:
            if isinstance(ann, ast.Subscript) and isinstance(ann.slice, ast.Tuple) and len(ann.slice.elts) == 2:
                ann = ann.slice.elts[1]
            else:
                continue
        elif name not in mod.QUERIES:
            continue
        c = type_check(ann)
        if c is not None:
            checks[name] = c
    return checks


def rules(mod, type_check=None, run=None):
    """把契約的規則變成「一整串操作」層級的規則：check(input, trace)。
    一般規則看每一步：check(step)。scope 寫 "trace" 的規則看整串：check(init, start 之後看到的, 每一步)。
    run 為 None 時（凱姆審契約，沒有實作）不放需要實作的固定條款 M2。"""
    out = []
    for r in mod.RULES:
        if r.get("scope") == "trace":
            def check(i, t, f=r["check"]):
                return bool(f(i["init"], t["start"], steps_of(i["init"], t)))
        else:
            def check(i, t, f=r["check"]):
                return all(f(s) for s in steps_of(i["init"], t))
        out.append({"id": r["id"], "text": r["text"], "check": check})

    if run is not None:
        def same_again(i, t):
            return run(copy.deepcopy(i["init"]), copy.deepcopy(i["ops"])) == t
        out.append({"id": "M2", "text": CLAUSES[1][1], "check": same_again})

    checks = type_checks(mod, type_check)
    if checks:
        def typed(i, t):
            for q, v in t["start"].items():
                if q in checks and not checks[q](v):
                    return False
            for s in t["steps"]:
                if s["error"] is None and s["op"] in checks and not checks[s["op"]](s["result"]):
                    return False
                if any(q in checks and not checks[q](v) for q, v in s["after"].items()):
                    return False
            return True
        out.append({"id": "M3", "text": CLAUSES[2][1], "check": typed})
    return out


class Reduced:
    """把有狀態的契約包成瓦沙克認得的「單一函式契約」：輸入是 {init, ops}，輸出是軌跡。"""

    def __init__(self, mod, type_check=None, funcs=None):
        from hypothesis import strategies as st
        self.NAME = mod.NAME
        self.SIGNATURE = mod.SIGNATURE
        self.DESCRIPTION = mod.DESCRIPTION
        self.CONJURATION = False
        validate_finite_examples(mod)
        cmds = [st.tuples(st.just(name), _arguments_strategy(args)) for name, args in mod.COMMANDS.items()]
        self.INPUTS = {"init": _arguments_strategy(mod.INIT),
                       "ops": st.lists(st.one_of(cmds), max_size=max_steps(mod))}
        self.EXAMPLES = [(example_input(ex), example_trace(ex)) for ex in mod.EXAMPLES]
        self.run = make_runner(mod, funcs) if funcs is not None else None
        self.RULES = rules(mod, type_check, self.run)

    def call(self, init, ops):
        return self.run(init, ops)


# ---------------------------------------------------------------- 給人和工匠看的文字

def public_view(mod):
    if is_framed(mod):
        return _framed_view(mod)
    lines = [
        "This stateful contract describes functions that accept and return plain data such as dictionaries, lists, and numbers.",
        "Function signatures:", *("  " + l.strip() for l in mod.SIGNATURE.strip().splitlines()),
        f"Purpose: {mod.DESCRIPTION}",
        "Implementation:",
        f"  {START}(initial_settings) returns the initial state.",
        "  Each command takes state and arguments, then returns (new_state, result).",
        "  Each query takes state and returns a value without modifying state.",
        "  The judge passes a copy of the state. Do not store state in module-level variables.",
        f"Commands: {', '.join(mod.COMMANDS)}. Queries: {', '.join(mod.QUERIES)}.",
    ]
    errs = getattr(mod, "ALLOWED_ERRORS", {})
    if errs:
        lines.append("Allowed exceptions (state stays unchanged): " +
                     "; ".join(f"{op} may raise {', '.join(e)}" for op, e in errs.items()))
    lines.append("Rules (checked after each step):")
    for r in mod.RULES:
        lines.append(f"  {r['id']}. {r['text']}")
    lines.append("Built-in stateful rules: " + "; ".join(f"{c} {t}" for c, t in CLAUSES))
    lines.append("Examples (step results and observations in order):")
    for n, ex in enumerate(mod.EXAMPLES, 1):
        lines.append(f"  Example {n}: after start({_args(ex['init'])}): {ex['start']}")
        for op, args, result, after in ex["steps"]:
            res = f"raised {result['raises']}" if isinstance(result, dict) and set(result) == {"raises"} \
                else f"returned {result!r}"
            lines.append(f"    {op}({_args(args)}) → {res}; state observed: {after}")
    return "\n".join(lines)


def _framed_view(mod):
    lines = [
        "The contract frame handles state and command wiring. Implement only the hooks below.",
        "Required hooks:", *("  " + l.strip() for l in mod.HOOKS.strip().splitlines()),
        f"Purpose: {getattr(mod, 'HOOK_DESCRIPTION', mod.DESCRIPTION)}",
        "Guarantees provided by the frame:", *(f"  - {t}" for t in mod.FRAME_TEXT),
        "Hooks must be pure: the same arguments must produce the same result. Module scope permits only imports, functions, and immutable constants "
        "(numbers, strings, and tuples). Defaults must be constant; classes and attribute mutations are not allowed.",
        f"Behavior of the frame and hooks together: {mod.DESCRIPTION}",
    ]
    lines.append("Rules for the complete implementation (checked after each step):")
    for r in mod.RULES:
        lines.append(f"  {r['id']}. {r['text']}")
    lines.append("Built-in rules: " + "; ".join(f"{c} {t}" for c, t in CLAUSES))
    lines.append("Examples for the complete implementation (step results and observations in order):")
    for n, ex in enumerate(mod.EXAMPLES, 1):
        lines.append(f"  Example {n}: after start({_args(ex['init'])}): {ex['start']}")
        for op, args, result, after in ex["steps"]:
            res = f"raised {result['raises']}" if isinstance(result, dict) and set(result) == {"raises"} \
                else f"returned {result!r}"
            lines.append(f"    {op}({_args(args)}) → {res}; state observed: {after}")
    return "\n".join(lines)


# ---------------------------------------------------------------- 凱姆：替有狀態的契約挑漏洞

def _with(trace, path, value):
    t = copy.deepcopy(trace)
    if path[0] == "start":
        t["start"][path[1]] = value
    elif path[0] == "result":
        t["steps"][path[1]]["result"] = value
    else:
        t["steps"][path[1]]["after"][path[2]] = value
    return t


def _peers(mod):
    """每個查詢在範例裡出現過的單一值（dict 會拆開看裡面的值），變造時拿來互換：
    例如把「聞願」換成範例裡別處出現過的「收契」。"""
    seen = {}

    def add(q, v):
        vals = seen.setdefault(q, [])
        for x in (v.values() if isinstance(v, dict) else [v]):
            if not isinstance(x, (dict, list)) and x not in vals:
                vals.append(x)
    for ex in mod.EXAMPLES:
        for q, v in ex["start"].items():
            add(q, v)
        for _op, _a, result, after in ex["steps"]:
            for q, v in after.items():
                add(q, v)
    return seen


def _alternatives(value, mutate, peers):
    """很像但不一樣的值。dict 逐個欄位變造（只改一個欄位），其他值用 mutate 加上同一種查詢出現過的別的值。"""
    if isinstance(value, dict):
        out = []
        for k, v in value.items():
            for m in _alternatives(v, mutate, peers):
                out.append(dict(value, **{k: m}))
        return out
    out = [p for p in peers if p != value and type(p) is type(value)]
    return out + [m for m in mutate(value) if m not in out]


def audit(mod, mutate, passes, type_check=None, per_spot=60):
    """回傳 (矛盾清單, 漏洞清單)，每一筆是 (哪裡, 契約說的, 別的答案)，都是給人看的字串。
    mutate(value) 給出「很像但不一樣」的值；passes(rule, input, trace) 檢查一條規則。"""
    rs = rules(mod, type_check)
    conflicts, gaps = [], []
    for n, ex in enumerate(mod.EXAMPLES, 1):
        inp, trace = example_input(ex), example_trace(ex)
        broken = [r["id"] for r in rs if not passes(r, inp, trace)]
        if broken:
            conflicts.append((f"Example {n} ({show_ops(inp['init'], inp['ops'])})", "as shown in the example", broken))
            continue
        spots = [(("start", q), f"Example {n}: after start, query {q}") for q in trace["start"]]
        for k, s in enumerate(trace["steps"]):
            label = f"Example {n}, step {k + 1}: {s['op']}({_args(s['args'])})"
            if s["error"] is None:
                spots.append((("result", k), f"{label}, return value"))
            spots += [(("after", k, q), f"After {label}, query {q}") for q in s["after"]]
        for path, label in spots:
            if path[0] == "start":
                old = trace["start"][path[1]]
            elif path[0] == "result":
                old = trace["steps"][path[1]]["result"]
            else:
                old = trace["steps"][path[1]]["after"][path[2]]
            tried = 0
            peers = _peers(mod).get(path[-1] if path[0] != "result" else None, [])
            if path[0] == "result":
                peers = [r for ex in mod.EXAMPLES for _o, _a, r, _x in ex["steps"]
                         if not isinstance(r, (dict, list))]
            for m in _alternatives(old, mutate, peers):
                if m == old:
                    continue
                tried += 1
                if tried > per_spot:
                    break
                if all(passes(r, inp, _with(trace, path, m)) for r in rs):
                    gaps.append((label, repr(old), repr(m)))
                    break   # 同一個位置只回報一個
    return conflicts, gaps


# ---------------------------------------------------------------- 給人看的反例

def _step_text(s):
    res = f"raised {s['error']}" if s["error"] else f"returned {s['result']!r}"
    return f"{s['op']}({_args(s['args'])}) {res}; state observed: {s['after']}"


def describe_trace(trace):
    return "; ".join([f"After start: {trace['start']}"] + [f"Step {k}: {_step_text(s)}"
                                                       for k, s in enumerate(trace["steps"], 1)])


def first_difference(expected, got):
    """範例沒過時，指出第一個不一樣的地方。"""
    if expected["start"] != got["start"]:
        return f"After start: expected {expected['start']}; observed {got['start']}"
    for k, (e, g) in enumerate(zip(expected["steps"], got["steps"]), 1):
        if e != g:
            return f"Step {k}: expected {_step_text(e)}; observed {_step_text(g)}"
    return "Different number of steps"


# ---------------------------------------------------------------- 給出題器的素材

def sample_pool(mod, k=40):
    """從契約的輸入格式固定抽出一批起始設定和各指令的參數（含範例裡用到的），給出題器挑。
    出題器只能從這裡挑值，所以排出來的操作一定在契約範圍內。"""
    from hypothesis import HealthCheck, given, settings
    validate_finite_examples(mod)

    def draw(strategy, seeds):
        out = []
        for v in seeds:
            if v not in out:
                out.append(copy.deepcopy(v))

        @settings(max_examples=k, derandomize=True, database=None, deadline=None,
                  suppress_health_check=list(HealthCheck))
        @given(strategy)
        def collect(v):
            if v not in out:
                out.append(copy.deepcopy(v))
        collect()
        return out

    inits = draw(_arguments_strategy(mod.INIT), [ex["init"] for ex in mod.EXAMPLES])
    commands = {}
    for name, args in mod.COMMANDS.items():
        seen = [a for ex in mod.EXAMPLES for op, a, _r, _x in ex["steps"] if op == name]
        commands[name] = draw(_arguments_strategy(args), seen)
    return {"init": inits, "commands": commands, "max_steps": max_steps(mod)}


def valid_plan(pool, seq):
    """出題器排出的一串操作是否只用了素材裡的值、長度在上限內。"""
    if not (isinstance(seq, dict) and set(seq) == {"init", "ops"} and seq["init"] in pool["init"]):
        return False
    ops = seq["ops"]
    if not isinstance(ops, (list, tuple)) or len(ops) > pool["max_steps"]:
        return False
    for op in ops:
        if not (isinstance(op, (list, tuple)) and len(op) == 2 and op[0] in pool["commands"]
                and op[1] in pool["commands"][op[0]]):
            return False
    return True


def as_input(seq):
    return {"init": copy.deepcopy(seq["init"]), "ops": [(op, copy.deepcopy(a)) for op, a in seq["ops"]]}


def quick_judge(mod, funcs, trials, extra=(), type_check=None, seed=None):
    """在同一個程序裡判一份實作（給題庫評分用，不做作弊檢查）。回傳 (有沒有被揭穿, 怎麼揭穿的)。
    跟瓦沙克一樣：先跑範例，再每條規則各隨機測 trials 組，最後補跑出題器排的操作。"""
    from hypothesis import HealthCheck, given, settings, strategies as st
    red = Reduced(mod, type_check, funcs)

    def bad(rule, inp):
        try:
            out = red.call(**copy.deepcopy(inp))
            return not rule["check"](copy.deepcopy(inp), copy.deepcopy(out))
        except Exception:
            return True

    for inp, expected in red.EXAMPLES:
        try:
            if red.call(**copy.deepcopy(inp)) != expected:
                return True, "範例"
        except Exception:
            return True, "範例"

    class Hit(Exception):
        pass
    for rule in red.RULES:
        @settings(max_examples=trials, derandomize=seed is None, database=None, deadline=None,
                  suppress_health_check=list(HealthCheck))
        @given(st.fixed_dictionaries(red.INPUTS))
        def t(inp):
            if bad(rule, inp):
                raise Hit()
        if seed is not None:
            from hypothesis import seed as fix_seed
            t = fix_seed(seed)(t)
        try:
            t()
        except BaseException as e:
            if isinstance(e, BaseExceptionGroup):
                e = e.exceptions[0]
            if isinstance(e, Hit) or not isinstance(e, KeyboardInterrupt):
                return True, f"隨機 {rule['id']}"
            raise
    for inp in extra:
        for rule in red.RULES:
            if bad(rule, inp):
                return True, f"出題器 {rule['id']}"
    return False, None

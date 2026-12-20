"""自己寫的驗證器：把「小函式 + FRAME」接起來，用 framed_contract 的 INIT/COMMANDS/RULES/EXAMPLES 判。
用法：python3 -I verify.py <hooks_spec.py> <frame.py> <hooks.py> [<hooks.py> ...]
"""
import ast, importlib.util, sys
from hypothesis import given, settings, strategies as st, HealthCheck

HERE = "/tmp/fw/b"

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

C = load(f"{HERE}/framed_contract.py", "contract")

def pure(src):
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
            if isinstance(node, ast.FunctionDef):
                for d in node.args.defaults + node.args.kw_defaults:
                    if d is not None and not isinstance(d, ast.Constant):
                        return False
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        if isinstance(node, ast.Assign):
            try: ast.literal_eval(node.value); continue
            except Exception: return False
        return False
    for n in ast.walk(tree):
        if isinstance(n, ast.ClassDef): return False
        if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            ts = n.targets if isinstance(n, ast.Assign) else [n.target]
            for t in ts:
                for x in ast.walk(t):
                    if isinstance(x, ast.Attribute): return False
        if isinstance(n, (ast.Global, ast.Nonlocal)): return False
    return True

def build(hooks_src, frame_src):
    ns = {}
    exec(compile(hooks_src + "\n" + frame_src, "<impl>", "exec"), ns)
    return ns

def obs(ns, state):
    return {q: ns[q](state) for q in C.QUERIES}

def run(ns, init, ops):
    state = ns["start"](**init)
    start = obs(ns, state)
    steps = []
    for op, args in ops:
        before = obs(ns, state)
        err, res = None, None
        try:
            state, res = ns[op](state, **args)
        except Exception as e:
            err = type(e).__name__
        after = obs(ns, state)
        steps.append({"op": op, "args": args, "before": before, "after": after,
                      "error": err, "result": res, "init": init})
    return start, steps

def check(init, start, steps):
    bad = []
    for r in C.RULES:
        if r.get("scope") == "trace":
            if not r["check"](init, start, steps): bad.append(r["id"])
        else:
            if not all(r["check"](s) for s in steps): bad.append(r["id"])
    return bad

op_st = st.one_of(*[st.tuples(st.just(k), st.fixed_dictionaries(v)) for k, v in C.COMMANDS.items()])
init_st = st.fixed_dictionaries(C.INIT)

def judge(ns, n=1500):
    # 範例
    try:
        r = _examples(ns)
    except Exception as e:
        return f"執行就停下 {type(e).__name__}: {e}"
    if r: return r
    return _random(ns, n)

def _examples(ns):
    for ex in C.EXAMPLES:
        start, steps = run(ns, ex["init"], [(o, a) for o, a, _, _ in ex["steps"]])
        if start != ex["start"]: return "範例 start 不符"
        for (o, a, want, wobs), s in zip(ex["steps"], steps):
            got = {"raises": s["error"]} if s["error"] else s["result"]
            if got != want or s["after"] != wobs: return f"範例不符：{o} {a}"
    return None

def _random(ns, n):
    found = []
    @settings(max_examples=n, deadline=None, suppress_health_check=list(HealthCheck), database=None)
    @given(init_st, st.lists(op_st, max_size=C.MAX_STEPS))
    def t(init, ops):
        start, steps = run(ns, init, ops)
        bad = check(init, start, steps)
        if bad:
            found.append(bad); raise AssertionError(bad)
    try:
        t(); return "通過"
    except AssertionError:
        return f"被裁判抓到（違反 {found[-1]}）"
    except Exception as e:
        return f"執行錯誤 {type(e).__name__}: {e}"

if __name__ == "__main__":
    spec = load(sys.argv[1], "hooks_spec")
    frame = open(sys.argv[2]).read()
    for p in sys.argv[3:]:
        src = open(p).read()
        name = p.rsplit("/", 1)[-1]
        if not pure(src):
            print(f"{name}: 不是純函式，退件"); continue
        try:
            ns = build(src, frame)
        except Exception as e:
            print(f"{name}: 接起來就壞 {type(e).__name__}: {e}"); continue
        print(f"{name}: {judge(ns)}")

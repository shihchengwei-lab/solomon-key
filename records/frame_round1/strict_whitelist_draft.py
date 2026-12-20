"""純函式白名單檢查（草稿）：小函式只准用一小組語法，其他一律退件。"""
import ast, builtins

SAFE_CALLS = {"len", "sum", "range", "min", "max", "abs", "int", "bool", "str", "sorted", "enumerate",
              "zip", "any", "all", "tuple", "frozenset", "reversed", "divmod", "round", "float"}
SAFE_ERRORS = {"ValueError", "TypeError", "KeyError", "IndexError", "ArithmeticError"}
NODES = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.If, ast.For, ast.While,
         ast.Break, ast.Continue, ast.Pass, ast.Assign, ast.AugAssign, ast.Expr, ast.Raise,
         ast.Name, ast.Load, ast.Store, ast.Constant, ast.Tuple, ast.List, ast.Dict, ast.Set,
         ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.IfExp, ast.Call, ast.keyword,
         ast.Subscript, ast.Slice, ast.GeneratorExp, ast.ListComp, ast.SetComp, ast.DictComp,
         ast.comprehension, ast.operator, ast.unaryop, ast.boolop, ast.cmpop, ast.expr_context,
         ast.JoinedStr, ast.FormattedValue)

def scan_strict(code, frame_names=()):
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"語法錯誤：{e.msg}"]
    problems = []
    top = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            top.add(node.name)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            top.add(node.targets[0].id)
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            pass
        else:
            problems.append(f"第 {node.lineno} 行：函式外面只准放函式定義和常數")
    for name in top:
        if hasattr(builtins, name) or name in frame_names or name.startswith("_"):
            problems.append(f"「{name}」跟內建名稱或框架名稱撞名，或以底線開頭（不准）")
    for node in ast.walk(tree):
        if not isinstance(node, NODES):
            problems.append(f"第 {getattr(node, 'lineno', '?')} 行用了不准的語法：{type(node).__name__}")
            continue
        if isinstance(node, ast.FunctionDef):
            if node.decorator_list or node.returns is not None or any(
                    a.annotation is not None for a in node.args.args + node.args.kwonlyargs):
                pass
            if node.decorator_list:
                problems.append(f"第 {node.lineno} 行用了裝飾器（不准）")
            if node.args.vararg or node.args.kwarg or node.args.defaults or node.args.kw_defaults:
                problems.append(f"第 {node.lineno} 行用了預設值或 *args/**kwargs（不准）")
            node.returns = None
            for a in node.args.args + node.args.kwonlyargs + node.args.posonlyargs:
                a.annotation = None
        if isinstance(node, (ast.Assign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if not (isinstance(t, ast.Name) or (isinstance(t, ast.Tuple) and all(isinstance(e, ast.Name) for e in t.elts))):
                    problems.append(f"第 {node.lineno} 行只准給區域變數賦值")
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            problems.append(f"第 {node.lineno} 行用了雙底線名稱")
        if isinstance(node, ast.Call):
            f = node.func
            if not isinstance(f, ast.Name) or not (f.id in SAFE_CALLS or f.id in SAFE_ERRORS or f.id in top):
                problems.append(f"第 {node.lineno} 行呼叫了不在名單上的東西")
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and hasattr(builtins, node.id) \
                and node.id not in SAFE_CALLS | SAFE_ERRORS | {"True", "False", "None"}:
            problems.append(f"第 {node.lineno} 行用了內建的「{node.id}」（不在名單上）")
    return sorted(set(problems))

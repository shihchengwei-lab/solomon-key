"""安德雷斐斯：揪出作弊。

兩件事：
1. 契約封印還在不在、指紋有沒有變（考卷有沒有被改）。
2. 實作有沒有偷碰不該碰的東西：只准用白名單裡的模組，
   不准開檔、不准執行字串、不准碰 __雙底線__ 的內部機關。

注意：這是原型用的靜態檢查，不是真正的安全沙箱。
"""
import ast

from . import contract

ALLOWED_IMPORTS = {
    "math", "itertools", "functools", "collections", "dataclasses", "typing",
    "fractions", "decimal", "heapq", "bisect", "re", "string", "operator",
    "statistics", "enum",
}
FORBIDDEN_NAMES = {
    "open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars",
    "getattr", "setattr", "delattr", "input", "breakpoint", "exit", "quit",
    "memoryview", "help",
}


def check_seal(path):
    seal = contract.read_seal(path)
    if seal is None:
        return ["契約還沒封印。請先用 seal 讓所羅門王確認。"]
    if contract.fingerprint(path) != seal["sha256"]:
        return ["契約內容和封印時不一樣：有人在封印後改過考卷。"]
    return []


def scan_code(code: str, func_name: str):
    problems = []
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"程式碼有語法錯誤：第 {e.lineno} 行 {e.msg}"]
    defined = False
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for m in mods:
                if m.split(".")[0] not in ALLOWED_IMPORTS:
                    problems.append(f"第 {node.lineno} 行引入了不允許的模組 {m}")
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            problems.append(f"第 {node.lineno} 行用了禁止的功能 {node.id}")
        elif isinstance(node, ast.Name) and "__" in node.id:
            problems.append(f"第 {node.lineno} 行碰了內部機關 {node.id}")
        elif isinstance(node, ast.Attribute) and "__" in node.attr:
            problems.append(f"第 {node.lineno} 行碰了內部機關 .{node.attr}")
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            problems.append(f"第 {node.lineno} 行改寫外部變數")
        elif isinstance(node, ast.FunctionDef) and node.name == func_name:
            defined = True
    if not defined:
        problems.append(f"沒有定義函式 {func_name}")
    return problems + _v2_problems(code, func_name, problems)


def _v2_problems(code, func_name, already):
    """新安德雷斐斯（第二代檢查）：題庫評分通過後換上，和舊檢查一起用，兩邊任一擋下就擋下。"""
    import importlib.util
    from pathlib import Path
    f = Path(__file__).with_name("hunters") / "andromalius_v4.py"
    if not f.exists():
        return []
    spec = importlib.util.spec_from_file_location("andromalius_current", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    try:
        extra = m.scan_code(code, func_name)
    except Exception as e:
        return [f"第二代檢查出錯（{type(e).__name__}），保守起見擋下"]
    return [f"（第二代）{p}" for p in extra] if not already else []

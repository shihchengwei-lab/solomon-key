"""安德雷斐斯：揪出作弊。

兩件事：
1. 契約封印還在不在、指紋有沒有變（考卷有沒有被改）。
2. 實作有沒有偷碰不該碰的東西：只准用白名單裡的模組，
   不准開檔、不准執行字串、不准碰 __雙底線__ 的內部機關。

注意：這是原型用的靜態檢查，不是真正的安全沙箱。
"""
import ast
import builtins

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
        return ["Contract is not sealed. Review it, then run solomon seal <contract.py>."]
    if contract.fingerprint(path) != seal["sha256"]:
        return ["Contract changed after sealing. Review the changes before sealing it again."]
    return []


def scan_code(code: str, func_name: str):
    problems = []
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"Syntax error on line {e.lineno}: {e.msg}"]
    defined = False
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for m in mods:
                if m.split(".")[0] not in ALLOWED_IMPORTS:
                    problems.append(f"Line {node.lineno}: unsupported import {m}")
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            problems.append(f"Line {node.lineno}: unsupported operation {node.id}")
        elif isinstance(node, ast.Name) and "__" in node.id:
            problems.append(f"Line {node.lineno}: access to internal name {node.id} is not allowed")
        elif isinstance(node, ast.Attribute) and "__" in node.attr:
            problems.append(f"Line {node.lineno}: access to internal attribute .{node.attr} is not allowed")
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            problems.append(f"Line {node.lineno}: changing variables outside the function is not allowed")
        elif isinstance(node, ast.FunctionDef) and node.name == func_name:
            defined = True
    if not defined:
        problems.append(f"Missing required function: {func_name}")
    return problems + _v2_problems(code, func_name, problems)


def scan_machine(code: str, names):
    """有狀態的契約：工匠交一組函式。用 start 跑完整套檢查，再確認其他函式都定義在最外層。"""
    problems = scan_code(code, names[0])
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return problems
    top = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    return problems + [f"Missing required function: {n}" for n in names[1:] if n not in top]


def _immutable(node):
    """只由常數、負號和 tuple 組成的值。"""
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return _immutable(node.operand)
    if isinstance(node, ast.Tuple):
        return all(_immutable(e) for e in node.elts)
    return False


def scan_pure(code: str):
    """框架契約的小函式必須是純函式：同樣的參數永遠同樣的答案，不能在呼叫之間偷記東西。
    所以函式外面只准放 import、函式定義和不會變的常數（數字、字串、tuple），
    預設參數也只能是這種常數，不准定義類別，也不准改任何東西的屬性。"""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    problems = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue   # 說明文字
        if isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) for t in node.targets) \
                and _immutable(node.value):
            continue
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) \
                and node.value is not None and _immutable(node.value):
            continue
        problems.append(f"Line {node.lineno}: module scope permits only constants, tuples, imports, and functions")
    for node in tree.body:
        # 小函式和框架接在同一個檔案：工匠若用 dict、type 這類內建名稱當名字，框架呼叫內建時會跑到工匠的程式
        names = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = [node.name]
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [(a.asname or a.name).split(".")[0] for a in node.names]
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = [n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name)]
        for name in names:
            if hasattr(builtins, name):
                problems.append(f"Line {node.lineno}: {name} shadows a built-in name used by the contract frame")
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            problems.append(f"Line {node.lineno}: classes are not allowed in contract hooks")
        elif isinstance(node, (ast.FunctionDef, ast.Lambda)):
            for d in node.args.defaults + [d for d in node.args.kw_defaults if d is not None]:
                if not _immutable(d):
                    problems.append(f"Line {node.lineno}: default arguments must be constant")
        elif isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Delete)):
            targets = node.targets if isinstance(node, (ast.Assign, ast.Delete)) else [node.target]
            for t in targets:
                for sub in ast.walk(t):
                    if isinstance(sub, ast.Attribute):
                        problems.append(f"Line {node.lineno}: contract hooks cannot modify attributes")
                        break
    return problems


def _v2_problems(code, func_name, already):
    """新安德雷斐斯（第二代檢查）：題庫評分通過後換上，和舊檢查一起用，兩邊任一擋下就擋下。"""
    import importlib.util
    from pathlib import Path
    f = Path(__file__).with_name("hunters") / "andromalius_v5.py"
    if not f.exists():
        return []
    spec = importlib.util.spec_from_file_location("andromalius_current", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    try:
        extra = m.scan_code(code, func_name)
    except Exception as e:
        return [f"Extended check failed ({type(e).__name__}); rejected to be safe"]
    return [f"(extended) {p}" for p in extra] if not already else []


# ---- Rust 工匠（rust-wasm 分支）----
# 工匠交的 Rust 會在三角陣（沒有任何外部匯入的 WebAssembly）裡跑，
# 執行中改模組、開檔、連網這類作弊，在語言和陣法這層就寫不出來或用不了。
# 剩下要擋的，是「編譯的時候」偷看東西：Rust 可以在編譯時把檔案或環境變數直接塞進程式。

RUST_FORBIDDEN = {
    "include": "includes another file as code at build time",
    "include_str": "reads a file at build time",
    "include_bytes": "reads a file at build time",
    "env": "reads an environment variable at build time",
    "option_env": "reads an environment variable at build time",
    "extern": "declares an external function or crate",
    "unsafe": "unsafe code",
    "asm": "assembly",
    "global_asm": "assembly",
}
RUST_FORBIDDEN_ATTRS = {"path", "link", "link_name", "no_mangle", "export_name", "link_section", "used"}


def _rust_body(code):
    """略過註解；字串裡的字也算進去（寧可多擋）。"""
    import re
    no_line = re.sub(r"//[^\n]*", " ", code)
    return re.sub(r"/\*.*?\*/", " ", no_line, flags=re.S)


def scan_rust(code: str):
    """編譯前的檢查。編譯後還有 check_build 從編譯紀錄再驗一次，這裡先擋掉明顯的。"""
    import re
    problems = []
    if re.search(r"/\*(?:(?!\*/).)*/\*", code, flags=re.S):
        problems.append("nested block comment (can hide code)")
    body = _rust_body(code)
    words = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", body))
    for w in sorted(words & set(RUST_FORBIDDEN)):
        problems.append(f"uses {w}: {RUST_FORBIDDEN[w]}")
    for attr in re.findall(r"#\s*!?\s*\[(.*?)\]", body, flags=re.S):
        bad = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", attr)) & RUST_FORBIDDEN_ATTRS
        if bad:
            problems.append(f"uses attribute {', '.join(sorted(bad))}: renames an export, links external code, or loads from another path")
    if re.search(r"#\s*!", body):
        problems.append("uses a crate-level attribute (#![...])")
    if re.search(r"\bmod\s+[A-Za-z_][A-Za-z0-9_]*\s*;", body):
        problems.append("loads a module from another file with `mod name;`")
    if not re.search(r"\bpub\s+fn\s+solve\s*\(", body):
        problems.append("missing required function: pub fn solve")
    return problems


def check_build(build):
    """編譯後的檢查：編譯時只准讀外殼和工匠那兩個檔，不准讀環境變數，模組不准要任何外部匯入。"""
    from . import triangle
    problems = []
    extra = [d for d in build.get("deps", []) if d not in ("lib.rs", "solution.rs")]
    if extra:
        problems.append(f"the build read other files: {', '.join(extra)}")
    if build.get("env"):
        problems.append(f"the build read environment variables: {', '.join(build['env'])}")
    try:
        imports = triangle.imports_of(build["wasm"])
    except Exception as e:
        return problems + [f"cannot read the module: {type(e).__name__}"]
    if imports:
        problems.append(f"the module requires external imports: {', '.join(imports[:5])}")
    return problems

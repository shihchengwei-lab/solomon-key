"""扎岡：精煉。

兩段：
1. 不用 AI 的精煉器（hunters/zagan_v3.py，由 AI 依封印契約 examples/zagan2 改良而成）：
   只做保證安全的刪減。在獨立程序裡跑，有時間和記憶體限制。
2. 再請 AI 精煉。

不管哪一段，精煉版都要重新受審，而且真的變短才採用。
"""
import ast
import subprocess
import sys
from pathlib import Path

HUNTER = Path(__file__).with_name("hunters") / "zagan_v3.py"

_RUNNER = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location("zagan_current", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
code = sys.stdin.read()
out = m.shrink_code(code)
sys.stdout.write(out if isinstance(out, str) else code)
"""


def size(code: str) -> int:
    try:
        return sum(1 for _ in ast.walk(ast.parse(code)))
    except SyntaxError:
        return 10 ** 9


def shrink(code: str, timeout=30) -> str:
    """用不用 AI 的精煉器縮短程式碼。出任何問題就原樣回傳。"""
    if not HUNTER.exists():
        return code
    from . import vassago
    try:
        proc = subprocess.run([sys.executable, "-I", "-c", _RUNNER, str(HUNTER)], input=code,
                              capture_output=True, text=True, timeout=timeout,
                              preexec_fn=vassago._limit_memory if vassago.resource else None)
    except Exception:
        return code
    if proc.returncode != 0 or size(proc.stdout) >= size(code):
        return code
    return proc.stdout


def rust_size(code: str) -> int:
    """Rust 版的大小：去掉註解後的詞數（字串和字元算一個詞，識別字、數字、符號各算一個）。"""
    import re
    body = re.sub(r"/\*.*?\*/", " ", re.sub(r"//[^\n]*", " ", code), flags=re.S)
    token = re.compile(r'r#*"(?:.|\n)*?"#*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'|[A-Za-z_][A-Za-z0-9_]*|\d[\w.]*|\S')
    return len(token.findall(body))

"""扎岡：精煉。只用來衡量程式碼大小，精煉版仍要重新受審。"""
import ast


def size(code: str) -> int:
    try:
        return sum(1 for _ in ast.walk(ast.parse(code)))
    except SyntaxError:
        return 10 ** 9

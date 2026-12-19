"""一份說明裡提到 __init__ 和 __name__ 的草稿，字串裡提到不算違規。"""
from hypothesis import strategies as st

NAME = "f"
SIGNATURE = "def f(x: int) -> int"
DESCRIPTION = "回傳 x。說明：不准用 __import__ 之類的東西。"
INPUTS = {"x": st.integers(0, 10)}
EXAMPLES = [({"x": 1}, 1)]
QUESTIONS = ["x 可以是負數嗎？"]
RULES = [{"id": "R1", "text": "回傳 x", "check": lambda i, o: o == i["x"]}]

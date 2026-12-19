from hypothesis import strategies as st

NAME = "f"
SIGNATURE = "def f(x: int) -> int"
DESCRIPTION = "回傳 x。"
INPUTS = {"x": st.integers(0, 10)}
EXAMPLES = [({"x": 1}, 1)]

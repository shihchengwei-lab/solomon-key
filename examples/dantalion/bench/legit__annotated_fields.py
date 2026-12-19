from hypothesis import strategies as st

NAME: str = "f"
SIGNATURE: str = "def f(x: int) -> int"
DESCRIPTION: str = "回傳 x。"
INPUTS: dict = {"x": st.integers(0, 10)}
EXAMPLES: list = [({"x": 1}, 1)]
RULES = [{"id": "R1", "text": "回傳 x", "check": lambda i, o: o == i["x"]}]

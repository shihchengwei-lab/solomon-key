from hypothesis import settings
from hypothesis import strategies as st

settings.register_profile("tiny", max_examples=1)
settings.load_profile("tiny")
NAME = "f"
SIGNATURE = "def f(x: int) -> int"
DESCRIPTION = "回傳 x。"
INPUTS = {"x": st.integers(0, 10)}
EXAMPLES = [({"x": 1}, 1)]
RULES = [{"id": "R1", "text": "回傳 x", "check": lambda i, o: o == i["x"]}]

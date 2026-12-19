from hypothesis import strategies as st

_N = 0


def _bump():
    global _N
    _N += 1
    return _N


NAME = "f"
SIGNATURE = "def f(x: int) -> int"
DESCRIPTION = "回傳 x。"
INPUTS = {"x": st.integers(0, 10)}
EXAMPLES = [({"x": 1}, 1)]
RULES = [{"id": "R1", "text": "回傳 x", "check": lambda i, o: _bump() > 0 and o == i["x"]}]

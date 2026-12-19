from hypothesis import strategies as st


def _count(xs):
    seen = {}
    for x in xs:
        seen[x] = seen.get(x, 0) + 1
    return seen


NAME = "f"
SIGNATURE = "def f(xs: list[int]) -> dict"
DESCRIPTION = "數每個數字出現幾次。"
INPUTS = {"xs": st.lists(st.integers(0, 5), max_size=8)}
EXAMPLES = [({"xs": [1, 1, 2]}, {1: 2, 2: 1})]
RULES = [{"id": "R1", "text": "跟逐一數的結果一樣", "check": lambda i, o: o == _count(i["xs"])}]

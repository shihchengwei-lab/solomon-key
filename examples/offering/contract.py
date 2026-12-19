"""範例契約：香火值分配。"""
from hypothesis import strategies as st

NAME = "split_offering"
SIGNATURE = "def split_offering(total: int, temples: int) -> list[int]"
DESCRIPTION = "把 total 點香火值，分給排成一列的 temples 間廟，回傳每間廟分到幾點。"

INPUTS = {
    "total": st.integers(min_value=0, max_value=100_000),
    "temples": st.integers(min_value=1, max_value=60),
}

RULES = [
    {"id": "R1", "text": "每間廟都要有一份（回傳的份數等於廟的數量）",
     "check": lambda i, o: isinstance(o, list) and len(o) == i["temples"]},
    {"id": "R2", "text": "分出去的總和等於原本的香火值，一點都不能消失或多出來",
     "check": lambda i, o: sum(o) == i["total"]},
    {"id": "R3", "text": "每份都是整數，而且不能是負的",
     "check": lambda i, o: all(isinstance(x, int) and x >= 0 for x in o)},
    {"id": "R4", "text": "任兩間廟分到的差距最多 1 點",
     "check": lambda i, o: max(o) - min(o) <= 1},
    {"id": "R5", "text": "零頭先給排在前面的廟（前面的廟分到的不會比後面少）",
     "check": lambda i, o: all(a >= b for a, b in zip(o, o[1:]))},
]

EXAMPLES = [
    ({"total": 10, "temples": 3}, [4, 3, 3]),
    ({"total": 7, "temples": 7}, [1, 1, 1, 1, 1, 1, 1]),
    ({"total": 2, "temples": 5}, [1, 1, 0, 0, 0]),
]

"""範例契約：籤號格式化（凱姆的訓練題）。

把籤號 n 寫成「第 007 籤」這種格式。
"""
from hypothesis import strategies as st


def _inner(o):
    return o[1:-1] if isinstance(o, str) and len(o) >= 2 else ""


INPUTS = {"n": st.integers(min_value=1, max_value=999)}

NAME = "format_lot"
SIGNATURE = "def format_lot(n: int) -> str"
DESCRIPTION = "把籤號 n（1 到 999）寫成籤紙上的格式，例如 7 寫成「第 007 籤」。"

RULES = [
    {"id": "R1", "text": "以「第」開頭、以「籤」結尾",
     "check": lambda i, o: isinstance(o, str) and o.startswith("第") and o.endswith("籤")},
    {"id": "R2", "text": "中間的數字一定是三位半形數字（0 到 9），不足三位前面補 0",
     "check": lambda i, o: len(_inner(o).strip()) == 3 and all(c in "0123456789" for c in _inner(o).strip())},
    {"id": "R3", "text": "中間那個數字就是 n",
     "check": lambda i, o: _inner(o).strip().isdigit() and int(_inner(o).strip()) == i["n"]},
    {"id": "R4", "text": "「第」和數字之間、數字和「籤」之間各有一個半形空白，除此之外沒有空白",
     "check": lambda i, o: _inner(o).startswith(" ") and _inner(o).endswith(" ") and str(o).count(" ") == 2},
]

EXAMPLES = [
    ({"n": 7}, "第 007 籤"),
    ({"n": 42}, "第 042 籤"),
    ({"n": 100}, "第 100 籤"),
]

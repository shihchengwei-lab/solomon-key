"""範例契約：照功德比例分配香油錢。

廟方收到 total 元香油錢，要依各分壇的功德權重按比例分，只能分整數元。
按比例算出來常有小數，零頭要照「誰的小數部分最大」來分（最大餘數法）。
"""
from fractions import Fraction
from hypothesis import strategies as st


def _quota(i):
    W = sum(i["weights"])
    return [Fraction(i["total"] * w, W) for w in i["weights"]]


def _winners(i):
    """應該多拿 1 元的分壇：小數部分大的優先，一樣大時排前面的優先。"""
    q = _quota(i)
    r = i["total"] - sum(int(x) for x in q)
    order = sorted(range(len(q)), key=lambda k: (-(q[k] - int(q[k])), k))
    return set(order[:r])


INPUTS = {
    "total": st.integers(min_value=0, max_value=10**12),
    "weights": st.lists(st.integers(min_value=0, max_value=10**6), min_size=1, max_size=12)
                 .filter(lambda ws: sum(ws) > 0),
}

NAME = "allocate_by_merit"
SIGNATURE = "def allocate_by_merit(total: int, weights: list[int]) -> list[int]"
DESCRIPTION = ("把 total 元依 weights（每個分壇的功德權重，至少一個大於 0）按比例分給各分壇，"
               "回傳每個分壇分到幾元。")

RULES = [
    {"id": "R1", "text": "每個分壇都有一份，而且都是不小於 0 的整數",
     "check": lambda i, o: isinstance(o, list) and len(o) == len(i["weights"])
     and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in o)},
    {"id": "R2", "text": "加起來剛好等於 total，一元都不能少也不能多",
     "check": lambda i, o: sum(o) == i["total"]},
    {"id": "R3", "text": "每個分壇拿到的，是按比例應得金額的「無條件捨去」或「無條件進位」，不能差更多",
     "check": lambda i, o: all(int(q) <= x <= int(q) + (q != int(q)) for q, x in zip(_quota(i), o))},
    {"id": "R4", "text": "功德權重是 0 的分壇一元都不分",
     "check": lambda i, o: all(x == 0 for w, x in zip(i["weights"], o) if w == 0)},
    {"id": "R5", "text": "零頭先給按比例算出來小數部分最大的分壇；小數部分一樣大時，排前面的先拿",
     "check": lambda i, o: {k for k, (q, x) in enumerate(zip(_quota(i), o)) if x > int(q)} == _winners(i)},
]

EXAMPLES = [
    ({"total": 100, "weights": [1, 1, 1]}, [34, 33, 33]),
    ({"total": 10, "weights": [3, 1]}, [8, 2]),
    ({"total": 7, "weights": [0, 2, 5]}, [0, 2, 5]),
    ({"total": 5, "weights": [1, 2]}, [2, 3]),
]

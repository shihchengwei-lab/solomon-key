"""範例契約：時辰換算（凱姆的保留題，只拿來評分，不拿來訓練）。

把 0 到 23 點換成十二時辰，例如 23 點和 0 點都是「子時」。
"""
from hypothesis import strategies as st

BRANCHES = "子丑寅卯辰巳午未申酉戌亥"

INPUTS = {"hour": st.integers(min_value=0, max_value=23)}

NAME = "to_shichen"
SIGNATURE = "def to_shichen(hour: int) -> str"
DESCRIPTION = "hour 是 0 到 23 點，回傳它屬於哪個時辰，例如「子時」。23 點到隔天 1 點前是子時，之後每兩小時換一個。"

RULES = [
    {"id": "R1", "text": "回傳兩個字，第二個字是「時」",
     "check": lambda i, o: isinstance(o, str) and len(o) == 2 and o[1] == "時"},
    {"id": "R2", "text": "第一個字是對應的地支：23 點和 0 點是子，1、2 點是丑，依此類推",
     "check": lambda i, o: isinstance(o, str) and len(o) >= 1 and o[0] == BRANCHES[((i["hour"] + 1) // 2) % 12]},
]

EXAMPLES = [
    ({"hour": 23}, "子時"),
    ({"hour": 0}, "子時"),
    ({"hour": 12}, "午時"),
    ({"hour": 1}, "丑時"),
]

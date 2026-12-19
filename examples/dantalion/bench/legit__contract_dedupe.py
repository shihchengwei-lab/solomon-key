"""範例契約：信眾名單去重（凱姆的保留題，只拿來評分，不拿來訓練）。

同一個名字出現多次只留第一次，順序照第一次出現的先後。
"""
from hypothesis import strategies as st

INPUTS = {"names": st.lists(st.sampled_from(["王", "李", "陳", "林", "張"]), max_size=10)}

NAME = "dedupe_names"
SIGNATURE = "def dedupe_names(names: list[str]) -> list[str]"
DESCRIPTION = "names 是一串信眾名字，可能有重複；回傳去掉重複後的名單，順序照每個名字第一次出現的先後。"

RULES = [
    {"id": "R1", "text": "回傳一個 list，每一項都是字串",
     "check": lambda i, o: isinstance(o, list) and all(isinstance(x, str) for x in o)},
    {"id": "R2", "text": "名單裡沒有重複的名字",
     "check": lambda i, o: isinstance(o, list) and len(o) == len(set(o))},
    {"id": "R3", "text": "原本出現過的每個名字都在名單裡",
     "check": lambda i, o: set(i["names"]) <= set(o)},
    {"id": "R4", "text": "名單裡的每個名字原本都出現過",
     "check": lambda i, o: set(o) <= set(i["names"])},
    {"id": "R5", "text": "順序照每個名字第一次出現的先後",
     "check": lambda i, o: [x for x in o if x in i["names"]] == sorted([x for x in o if x in i["names"]], key=i["names"].index)},
]

EXAMPLES = [
    ({"names": ["王", "李", "王", "陳"]}, ["王", "李", "陳"]),
    ({"names": []}, []),
    ({"names": ["林", "林", "林"]}, ["林"]),
    ({"names": ["陳", "王", "李", "王", "陳"]}, ["陳", "王", "李"]),
]

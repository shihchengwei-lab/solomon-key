"""範例契約：拆開疏文名單（凱姆的訓練題）。

疏文上的名字用「、」隔開，要拆成一個一個名字。
"""
from hypothesis import strategies as st

INPUTS = {
    "text": st.lists(st.text(alphabet="王李陳林小明大華一二", min_size=1, max_size=3), max_size=6).map("、".join),
}

NAME = "split_names"
SIGNATURE = "def split_names(text: str) -> list[str]"
DESCRIPTION = "text 是用「、」隔開的名字（可能是空字串），回傳拆開後的名字清單。"

RULES = [
    {"id": "R1", "text": "回傳一個 list，每一項都是字串",
     "check": lambda i, o: isinstance(o, list) and all(isinstance(x, str) for x in o)},
    {"id": "R2", "text": "用「、」把各項接起來，就是原本的 text",
     "check": lambda i, o: "、".join(o) == i["text"]},
    {"id": "R3", "text": "每一項裡面都沒有「、」",
     "check": lambda i, o: all("、" not in x for x in o)},
    {"id": "R4", "text": "沒有任何一項是空字串（text 是空字串時回傳空清單）",
     "check": lambda i, o: all(x != "" for x in o)},
]

EXAMPLES = [
    ({"text": "王小明、李大華、陳一"}, ["王小明", "李大華", "陳一"]),
    ({"text": "林"}, ["林"]),
    ({"text": "王、李"}, ["王", "李"]),
    ({"text": ""}, []),
]

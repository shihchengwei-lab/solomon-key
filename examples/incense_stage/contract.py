"""有狀態的契約範例：香火累積，跨過門檻就升一個階段（共五階，第 0 到第 4 階）。

這是示範格式用的例子，門檻由 start 的設定決定，不是《願行》的真實規則。
"""
from hypothesis import strategies as st

KIND = "machine"
NAME = "incense_stage"
SIGNATURE = """
def start(thresholds: list[int]) -> dict
def offer(state: dict, amount: int) -> tuple[dict, int]
def incense(state: dict) -> int
def stage(state: dict) -> int
"""
DESCRIPTION = (
    "記錄一位信徒累積的香火。thresholds 是四個由小到大的門檻，香火到達第幾個門檻，就在第幾階"
    "（一個都沒到是第 0 階，四個都到是第 4 階）。offer 是供奉 amount 點香火，回傳供奉後的香火總數；"
    "amount 小於 1 時不收，丟出 ValueError。incense 查目前香火，stage 查目前階段。"
)

INIT = {
    "thresholds": st.lists(st.integers(min_value=1, max_value=300), min_size=4, max_size=4, unique=True).map(sorted),
}
COMMANDS = {
    "offer": {"amount": st.integers(min_value=-5, max_value=120)},
}
QUERIES = ["incense", "stage"]
ALLOWED_ERRORS = {"offer": ["ValueError"]}
MAX_STEPS = 20


def reached(init, incense):
    return sum(1 for t in init["thresholds"] if incense >= t)


RULES = [
    {"id": "R1", "scope": "trace", "text": "一開始香火是 0，在第 0 階",
     "check": lambda init, start, steps: start == {"incense": 0, "stage": 0}},
    {"id": "R2", "text": "供奉 1 點以上會成功：香火剛好增加供奉的數量，回傳值就是供奉後的香火",
     "check": lambda s: s["args"]["amount"] < 1 or (
         s["error"] is None
         and s["after"]["incense"] == s["before"]["incense"] + s["args"]["amount"]
         and s["result"] == s["after"]["incense"])},
    {"id": "R3", "text": "供奉小於 1 點時丟出 ValueError，香火和階段都不變",
     "check": lambda s: s["args"]["amount"] >= 1 or (
         s["error"] == "ValueError" and s["after"] == s["before"])},
    {"id": "R4", "text": "階段等於香火已經到達（大於或等於）的門檻數量",
     "check": lambda s: s["after"]["stage"] == reached(s["init"], s["after"]["incense"])},
]

EXAMPLES = [
    {"init": {"thresholds": [10, 30, 60, 100]},
     "start": {"incense": 0, "stage": 0},
     "steps": [
         ("offer", {"amount": 12}, 12, {"incense": 12, "stage": 1}),
         ("offer", {"amount": 0}, {"raises": "ValueError"}, {"incense": 12, "stage": 1}),
         ("offer", {"amount": 18}, 30, {"incense": 30, "stage": 2}),
         ("offer", {"amount": 100}, 130, {"incense": 130, "stage": 4}),
     ]},
]

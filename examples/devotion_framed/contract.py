"""《願行》虔誠度五階段：附框架的版本（草稿，未封印）。

規則、範例和起始設定跟已封印的 examples/devotion/contract.py 一樣；差別是換日、換隨行、
步數只加給當下隨行、虔誠度只增不減，改由下面的 FRAME 負責，工匠只寫兩個小函式。
"""
from hypothesis import strategies as st

KIND = "machine"
NAME = "devotion"
SIGNATURE = """
def start(thresholds: list[int], deities: list[str]) -> dict
def walk(state: dict, steps: int) -> tuple[dict, int]
def switch(state: dict, deity: str) -> tuple[dict, str]
def new_day(state: dict) -> tuple[dict, None]
def companion(state: dict) -> str
def devotion(state: dict) -> dict[str, int]
def stages(state: dict) -> dict[str, str]
"""
STAGES = ["初應", "聞願", "收契", "虔信", "同行"]
DESCRIPTION = (
    "一位玩家對每位神明的虔誠度。deities 是玩家有的神明，第一位是起始的隨行神明。"
    "thresholds 是四個由小到大的門檻，依序是聞願、收契、虔信、同行；虔誠度（累積步數）到達幾個門檻，"
    "就在第幾階：一個都沒到是初應，四個都到是同行。"
    "walk 是玩家走了 steps 步，只算給當下的隨行神明，回傳這位神明累積後的虔誠度；steps 小於 0 時丟出 ValueError。"
    "switch 是把隨行換成 deity，回傳新的隨行神明；每天最多換一次，不能換成不在名單上的神明，"
    "也不能換成現在的隨行，這些情況丟出 ValueError。new_day 是過了一天，隨行沿用前一天，又可以換一次。"
    "companion 查目前隨行，devotion 查每位神明的虔誠度，stages 查每位神明的階段名稱"
    "（初應、聞願、收契、虔信、同行）。虔誠度永久不衰減。"
)

NAMES = ["甲", "乙", "丙", "丁"]
INIT = {
    # 一半機會用很小的門檻，讓隨機走路常常剛好踩在門檻上
    "thresholds": st.one_of(
        st.lists(st.integers(min_value=1, max_value=40), min_size=4, max_size=4, unique=True).map(sorted),
        st.lists(st.integers(min_value=1, max_value=600_000), min_size=4, max_size=4, unique=True).map(sorted),
    ),
    "deities": st.lists(st.sampled_from(NAMES), min_size=1, max_size=4, unique=True),
}
COMMANDS = {
    "walk": {"steps": st.one_of(st.integers(min_value=-3, max_value=15),
                                st.integers(min_value=-1000, max_value=150_000))},
    "switch": {"deity": st.sampled_from(NAMES + ["戊"])},
    "new_day": {},
}
QUERIES = ["companion", "devotion", "stages"]
ALLOWED_ERRORS = {"walk": ["ValueError"], "switch": ["ValueError"]}
MAX_STEPS = 20


def stage_of(thresholds, steps):
    return STAGES[sum(1 for t in thresholds if steps >= t)]


def first_day_ok(init, start, steps):
    deities = init["deities"]
    return start == {"companion": deities[0],
                     "devotion": {d: 0 for d in deities},
                     "stages": {d: "初應" for d in deities}}


def walk_ok(s):
    if s["op"] != "walk":
        return True
    n, before, after = s["args"]["steps"], s["before"], s["after"]
    if n < 0:
        return s["error"] == "ValueError" and after == before
    who = before["companion"]
    want = dict(before["devotion"])
    want[who] = want[who] + n
    return (s["error"] is None and after["devotion"] == want
            and after["companion"] == who and s["result"] == want[who])


def switch_rule(init, start, steps):
    switched_today = False
    for s in steps:
        if s["op"] == "new_day":
            switched_today = False
        elif s["op"] == "switch":
            target, before, after = s["args"]["deity"], s["before"], s["after"]
            can = (not switched_today and target in init["deities"] and target != before["companion"])
            if can:
                if not (s["error"] is None and s["result"] == target
                        and after == dict(before, companion=target)):
                    return False
                switched_today = True
            elif not (s["error"] == "ValueError" and after == before):
                return False
    return True


RULES = [
    {"id": "R1", "scope": "trace", "text": "一開始每位神明的虔誠度都是 0、都在初應，隨行是名單上第一位",
     "check": first_day_ok},
    {"id": "R2", "text": "走路的步數只加到當下的隨行神明，剛好加那麼多，其他神明和隨行都不變，"
                         "回傳隨行神明加完後的虔誠度；步數小於 0 時丟出 ValueError，什麼都不變",
     "check": walk_ok},
    {"id": "R3", "scope": "trace",
     "text": "換隨行：換成名單上另一位、而且這一天還沒換過時成功，隨行變成那位，回傳那位，虔誠度不變；"
             "其他情況丟出 ValueError，什麼都不變。過了一天又可以換一次",
     "check": switch_rule},
    {"id": "R4", "text": "過一天時隨行沿用前一天，虔誠度和階段都不變",
     "check": lambda s: s["op"] != "new_day" or (s["error"] is None and s["after"] == s["before"])},
    {"id": "R5", "text": "每位神明的階段，由虔誠度到達（大於或等於）幾個門檻決定：0 個初應、1 個聞願、2 個收契、3 個虔信、4 個同行",
     "check": lambda s: s["after"]["stages"] == {d: stage_of(s["init"]["thresholds"], v)
                                                 for d, v in s["after"]["devotion"].items()}},
    {"id": "R6", "text": "虔誠度永久不衰減：做完任何一步，每位神明的虔誠度都不比做之前少",
     "check": lambda s: all(s["after"]["devotion"][d] >= v for d, v in s["before"]["devotion"].items())},
]

T = [10000, 50000, 200000, 500000]
EXAMPLES = [
    {"init": {"thresholds": T, "deities": ["甲", "乙"]},
     "start": {"companion": "甲", "devotion": {"甲": 0, "乙": 0}, "stages": {"甲": "初應", "乙": "初應"}},
     "steps": [
         ("walk", {"steps": 9999}, 9999,
          {"companion": "甲", "devotion": {"甲": 9999, "乙": 0}, "stages": {"甲": "初應", "乙": "初應"}}),
         ("walk", {"steps": 1}, 10000,
          {"companion": "甲", "devotion": {"甲": 10000, "乙": 0}, "stages": {"甲": "聞願", "乙": "初應"}}),
         ("switch", {"deity": "乙"}, "乙",
          {"companion": "乙", "devotion": {"甲": 10000, "乙": 0}, "stages": {"甲": "聞願", "乙": "初應"}}),
         ("walk", {"steps": 3000}, 3000,
          {"companion": "乙", "devotion": {"甲": 10000, "乙": 3000}, "stages": {"甲": "聞願", "乙": "初應"}}),
         ("switch", {"deity": "甲"}, {"raises": "ValueError"},
          {"companion": "乙", "devotion": {"甲": 10000, "乙": 3000}, "stages": {"甲": "聞願", "乙": "初應"}}),
         ("new_day", {}, None,
          {"companion": "乙", "devotion": {"甲": 10000, "乙": 3000}, "stages": {"甲": "聞願", "乙": "初應"}}),
         ("switch", {"deity": "乙"}, {"raises": "ValueError"},
          {"companion": "乙", "devotion": {"甲": 10000, "乙": 3000}, "stages": {"甲": "聞願", "乙": "初應"}}),
         ("switch", {"deity": "甲"}, "甲",
          {"companion": "甲", "devotion": {"甲": 10000, "乙": 3000}, "stages": {"甲": "聞願", "乙": "初應"}}),
         ("walk", {"steps": 490000}, 500000,
          {"companion": "甲", "devotion": {"甲": 500000, "乙": 3000}, "stages": {"甲": "同行", "乙": "初應"}}),
         ("walk", {"steps": -5}, {"raises": "ValueError"},
          {"companion": "甲", "devotion": {"甲": 500000, "乙": 3000}, "stages": {"甲": "同行", "乙": "初應"}}),
         ("switch", {"deity": "丙"}, {"raises": "ValueError"},
          {"companion": "甲", "devotion": {"甲": 500000, "乙": 3000}, "stages": {"甲": "同行", "乙": "初應"}}),
     ]},
    {"init": {"thresholds": T, "deities": ["丙"]},
     "start": {"companion": "丙", "devotion": {"丙": 0}, "stages": {"丙": "初應"}},
     "steps": [
         ("walk", {"steps": 0}, 0, {"companion": "丙", "devotion": {"丙": 0}, "stages": {"丙": "初應"}}),
         ("walk", {"steps": 200000}, 200000, {"companion": "丙", "devotion": {"丙": 200000}, "stages": {"丙": "虔信"}}),
     ]},
]


# ---------- 框架（跟契約一起封印；工匠看得到說明，改不到程式）----------
HOOKS = """
def credit(steps: int) -> int
def stage_name(thresholds: list[int], devotion: int) -> str
"""
HOOK_DESCRIPTION = (
    "credit 決定走了 steps 步時，虔誠度要加多少：steps 小於 0 時丟出 ValueError，否則回傳要加的點數。"
    "stage_name 給四個由小到大的門檻（依序是聞願、收契、虔信、同行）和一個虔誠度，回傳階段名稱："
    "初應、聞願、收契、虔信、同行之一。"
)
FRAME_TEXT = [
    "每位神明的虔誠度、目前隨行、今天換過了沒，都由框架記",
    "走路時把 credit 的結果只加給當下的隨行神明，回傳加完後的虔誠度；credit 回傳負數或不是整數時框架當場停下",
    "每天最多換一次隨行，不能換成名單外的神明，也不能換成現在的隨行；過一天恢復可以換一次，隨行沿用",
    "查階段時，對每位神明呼叫 stage_name",
]
FRAME = """
class FrameError(Exception):
    pass  # 工匠的小函式違反框架的保證（例如回傳負數），框架當場停下


def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False}


def walk(state, steps):
    add = credit(steps)
    if type(add) is not int or add < 0:
        raise FrameError("credit 必須回傳 0 以上的整數")
    state["d"][state["c"]] += add
    return state, state["d"][state["c"]]


def switch(state, deity):
    if state["sw"] or deity not in state["d"] or deity == state["c"]:
        raise ValueError("cannot switch")
    state["c"] = deity
    state["sw"] = True
    return state, deity


def new_day(state):
    state["sw"] = False
    return state, None


def companion(state):
    return state["c"]


def devotion(state):
    return dict(state["d"])


def stages(state):
    return {k: stage_name(list(state["t"]), v) for k, v in state["d"].items()}
"""

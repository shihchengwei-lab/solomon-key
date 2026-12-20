# ==== 框架（封印，工匠改不到）====
# 狀態只有五樣東西：門檻、神明名單、隨行、每位神明的虔誠度、今天換過了沒。
# 沒有日數、次數、紀錄、快取；每一步都產生新的狀態，不改舊的。
# 小函式在載入時就綁定成框架自己的名字，之後呼叫期間改全域名稱也影響不到框架。

_FRAME_STAGES = ("初應", "聞願", "收契", "虔信", "同行")
_frame_hook_stage_index = stage_index
_frame_hook_may_switch = may_switch


def _frame_state(thresholds, deities, companion_, devotion_, switched_today):
    return {
        "thresholds": tuple(thresholds),
        "deities": tuple(deities),
        "companion": companion_,
        "devotion": dict(devotion_),
        "switched_today": bool(switched_today),
    }


def _frame_stage_name(state, value):
    n = _frame_hook_stage_index(tuple(state["thresholds"]), int(value))
    if type(n) is not int or not 0 <= n <= 4:
        raise RuntimeError("stage_index 必須回傳 0 到 4 的整數")
    return _FRAME_STAGES[n]


def start(thresholds, deities):
    return _frame_state(thresholds, deities, deities[0], {d: 0 for d in deities}, False)


def walk(state, steps):
    if steps < 0:
        raise ValueError("steps 不能小於 0")
    who = state["companion"]
    dev = dict(state["devotion"])
    dev[who] = dev[who] + steps
    new = _frame_state(state["thresholds"], state["deities"], who, dev, state["switched_today"])
    return new, dev[who]


def switch(state, deity):
    ok = _frame_hook_may_switch(tuple(state["deities"]), state["companion"], deity,
                                bool(state["switched_today"]))
    if type(ok) is not bool:
        raise RuntimeError("may_switch 必須回傳 True 或 False")
    if not ok:
        raise ValueError("今天不能換成這位隨行")
    new = _frame_state(state["thresholds"], state["deities"], deity, state["devotion"], True)
    return new, deity


def new_day(state):
    new = _frame_state(state["thresholds"], state["deities"], state["companion"],
                       state["devotion"], False)
    return new, None


def companion(state):
    return state["companion"]


def devotion(state):
    return dict(state["devotion"])


def stages(state):
    return {d: _frame_stage_name(state, v) for d, v in state["devotion"].items()}

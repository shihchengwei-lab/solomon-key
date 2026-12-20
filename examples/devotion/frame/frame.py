# 五階段框架：換日、每天最多換一次隨行、步數只加給當下隨行、虔誠度只增不減，都由這段固定程式負責。
# 工匠只寫兩個小函式：credit(steps) 這一步加多少、stage_name(thresholds, devotion) 幾步算哪一階。
# 判題時把這段和工匠的小函式接成一份實作，交給已封印的 examples/devotion/contract.py 判。


class FrameError(Exception):
    """工匠的小函式違反框架的保證（例如回傳負數），框架當場停下。"""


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

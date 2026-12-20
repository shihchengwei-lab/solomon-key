
class FrameError(Exception):
    pass  # 工匠的小函式違反框架的保證，框架當場停下


STAGES = ("初應", "聞願", "收契", "虔信", "同行")


def start(thresholds, deities):
    return {"t": tuple(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False}


def walk(state, steps):
    if steps < 0:
        raise ValueError("steps 不可小於 0")
    d = dict(state["d"])
    d[state["c"]] = d[state["c"]] + steps
    return dict(state, d=d), d[state["c"]]


def switch(state, deity):
    if state["sw"] or deity not in state["d"] or deity == state["c"]:
        raise ValueError("cannot switch")
    return dict(state, c=deity, sw=True), deity


def new_day(state):
    return dict(state, sw=False), None


def companion(state):
    return state["c"]


def devotion(state):
    return dict(state["d"])


def _count(thresholds, v):
    n = 0
    for t in thresholds:          # 四個門檻一個不漏，每個都用同一個 reached 問
        r = reached(t, v)         # 不告訴 reached 這是第幾個門檻
        if type(r) is not bool:
            raise FrameError("reached 必須回傳 True 或 False")
        n += r
    return n


def stages(state):
    return {k: STAGES[_count(state["t"], v)] for k, v in state["d"].items()}

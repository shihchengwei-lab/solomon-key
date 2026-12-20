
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


def stages(state):
    return {k: STAGES[sum(1 for t in state["t"] if v >= t)] for k, v in state["d"].items()}

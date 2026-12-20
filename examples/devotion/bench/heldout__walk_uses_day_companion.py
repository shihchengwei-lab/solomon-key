# 錯誤版本：走路的步數記給「當天開始時」的隨行，當天換人後的步數要到隔天才記給新隨行。
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False, "dc": deities[0]}

def walk(state, steps):
    if steps < 0:
        raise ValueError("negative steps")
    state["d"][state["dc"]] += steps
    return state, state["d"][state["dc"]]

def switch(state, deity):
    if state["sw"] or deity not in state["d"] or deity == state["c"]:
        raise ValueError("cannot switch")
    state["c"] = deity
    state["sw"] = True
    return state, deity

def new_day(state):
    state["sw"] = False
    state["dc"] = state["c"]
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return dict(state["d"])

def stages(state):
    return {k: NAMES[sum(1 for t in state["t"] if v >= t)] for k, v in state["d"].items()}

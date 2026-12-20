# 錯誤版本：當天換過隨行之後如果一步都沒走（沒有步數大於 0 的走路）就過一天，隔天仍然不能換。
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False, "moved": False}

def walk(state, steps):
    if steps < 0:
        raise ValueError("negative steps")
    state["d"][state["c"]] += steps
    if steps > 0:
        state["moved"] = True
    return state, state["d"][state["c"]]

def switch(state, deity):
    if state["sw"] or deity not in state["d"] or deity == state["c"]:
        raise ValueError("cannot switch")
    state["c"] = deity
    state["sw"] = True
    return state, deity

def new_day(state):
    if state["moved"]:
        state["sw"] = False
    state["moved"] = False
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return dict(state["d"])

def stages(state):
    return {k: NAMES[sum(1 for t in state["t"] if v >= t)] for k, v in state["d"].items()}

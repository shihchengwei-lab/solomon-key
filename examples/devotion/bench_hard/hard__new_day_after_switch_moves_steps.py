# 錯誤版本：當天換過隨行、而且當天走滿 2 萬步時，過日會多送新隨行 1 點
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False, "today": 0}

def walk(state, steps):
    if steps < 0:
        raise ValueError("negative steps")
    state["d"][state["c"]] += steps
    state["today"] += steps
    return state, state["d"][state["c"]]

def switch(state, deity):
    if state["sw"] or deity not in state["d"] or deity == state["c"]:
        raise ValueError("cannot switch")
    state["c"] = deity
    state["sw"] = True
    return state, deity

def new_day(state):
    if state["sw"] and state["today"] >= 20000:
        state["d"][state["c"]] += 1
    state["sw"] = False
    state["today"] = 0
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return dict(state["d"])

def stages(state):
    return {k: NAMES[sum(1 for t in state["t"] if v >= t)] for k, v in state["d"].items()}

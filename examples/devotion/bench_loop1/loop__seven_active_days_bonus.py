# 錯誤版本：同一位迎請來的隨行累積七個有走路的日子時發「七日精進」獎勵，獎勵步數誤寫進虔誠度（多加 1000），回傳值也跟著多。
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False, "active": None, "walked": False}

def walk(state, steps):
    if steps < 0:
        raise ValueError("negative steps")
    state["d"][state["c"]] += steps
    if state["active"] is not None and not state["walked"]:
        state["active"] += 1
        if state["active"] == 7:
            state["d"][state["c"]] += 1000
    state["walked"] = True
    return state, state["d"][state["c"]]

def switch(state, deity):
    if state["sw"] or deity not in state["d"] or deity == state["c"]:
        raise ValueError("cannot switch")
    state["c"] = deity
    state["sw"] = True
    state["active"] = 0
    state["walked"] = False
    return state, deity

def new_day(state):
    state["sw"] = False
    state["walked"] = False
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return dict(state["d"])

def stages(state):
    return {k: NAMES[sum(1 for t in state["t"] if v >= t)] for k, v in state["d"].items()}

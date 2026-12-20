# 錯誤版本：換隨行時的「交接」程式：卸任的隨行若從迎請上任起已滿 14 天，虔誠度被整理成目前階段的門檻值（多出的步數被捨去），違反永不衰減。起始隨行沒有迎請紀錄所以不受影響。
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False, "tenure": None}

def walk(state, steps):
    if steps < 0:
        raise ValueError("negative steps")
    state["d"][state["c"]] += steps
    return state, state["d"][state["c"]]

def switch(state, deity):
    if state["sw"] or deity not in state["d"] or deity == state["c"]:
        raise ValueError("cannot switch")
    old = state["c"]
    if state["tenure"] is not None and state["tenure"] >= 14:
        reached = [t for t in state["t"] if state["d"][old] >= t]
        state["d"][old] = reached[-1] if reached else 0
    state["tenure"] = 0
    state["c"] = deity
    state["sw"] = True
    return state, deity

def new_day(state):
    state["sw"] = False
    if state["tenure"] is not None:
        state["tenure"] += 1
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return dict(state["d"])

def stages(state):
    return {k: NAMES[sum(1 for t in state["t"] if v >= t)] for k, v in state["d"].items()}

# 錯誤版本：一次走路最多只升一階，一口氣跨過兩個門檻時階段落後
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False, "st": {x: 0 for x in deities}}

def walk(state, steps):
    if steps < 0:
        raise ValueError("negative steps")
    state["d"][state["c"]] += steps
    reach = sum(1 for t in state["t"] if state["d"][state["c"]] >= t)
    state["st"][state["c"]] = min(reach, state["st"][state["c"]] + 1)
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
    return {k: NAMES[v] for k, v in state["st"].items()}

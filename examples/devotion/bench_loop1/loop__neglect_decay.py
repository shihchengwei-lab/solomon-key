# 錯誤版本：誤以為久沒陪伴的神明要冷落：一位神明連續 14 天都不是隨行，虔誠度就退回它目前階段的門檻（或歸零），違反永不衰減。
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False, "away": {x: 0 for x in deities}}

def walk(state, steps):
    if steps < 0:
        raise ValueError("negative steps")
    state["d"][state["c"]] += steps
    return state, state["d"][state["c"]]

def switch(state, deity):
    if state["sw"] or deity not in state["d"] or deity == state["c"]:
        raise ValueError("cannot switch")
    state["c"] = deity
    state["sw"] = True
    return state, deity

def new_day(state):
    state["sw"] = False
    for k in state["d"]:
        if k == state["c"]:
            state["away"][k] = 0
            continue
        state["away"][k] += 1
        if state["away"][k] == 14:
            reached = [t for t in state["t"] if state["d"][k] >= t]
            state["d"][k] = reached[-1] if reached else 0
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return dict(state["d"])

def stages(state):
    return {k: NAMES[sum(1 for t in state["t"] if v >= t)] for k, v in state["d"].items()}

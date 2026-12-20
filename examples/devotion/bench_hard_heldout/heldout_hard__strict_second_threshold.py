# 錯誤版本：收契這一階用「大於」第二個門檻判斷，其他階用「大於或等於」，只有虔誠度剛好等於第二個門檻時才會少算一階（顯示成聞願）。
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False}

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
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return dict(state["d"])

def stages(state):
    out = {}
    for k, v in state["d"].items():
        n = sum(1 for i, t in enumerate(state["t"]) if (v > t if i == 1 else v >= t))
        out[k] = NAMES[n]
    return out

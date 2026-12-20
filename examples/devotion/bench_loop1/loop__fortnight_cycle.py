# 錯誤版本：換隨行的紀錄借用雙週活動的「兩週第幾天」(14 天循環)，上次換隨行剛好滿 14 天的那天被當成同一天，換隨行被誤拒。
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "day": 0, "last": -1}

def walk(state, steps):
    if steps < 0:
        raise ValueError("negative steps")
    state["d"][state["c"]] += steps
    return state, state["d"][state["c"]]

def switch(state, deity):
    if state["last"] == state["day"] or deity not in state["d"] or deity == state["c"]:
        raise ValueError("cannot switch")
    state["c"] = deity
    state["last"] = state["day"]
    return state, deity

def new_day(state):
    state["day"] = (state["day"] + 1) % 14
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return dict(state["d"])

def stages(state):
    return {k: NAMES[sum(1 for t in state["t"] if v >= t)] for k, v in state["d"].items()}

# 錯誤版本：換隨行的「今天換過沒」用星期幾（天數除以 7 的餘數）記錄，換過之後剛好過 7 的倍數天、中間沒再換成功，再換一次會被誤擋。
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
    state["day"] = (state["day"] + 1) % 7
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return dict(state["d"])

def stages(state):
    return {k: NAMES[sum(1 for t in state["t"] if v >= t)] for k, v in state["d"].items()}

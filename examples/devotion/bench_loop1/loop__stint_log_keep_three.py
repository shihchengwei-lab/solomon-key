# 錯誤版本：虔誠度由每段陪伴紀錄加總而來，每位神明只保留最近三段陪伴紀錄，第四次成為隨行時最早那段的步數被丟掉，虔誠度變少。
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "log": {x: ([0] if x == deities[0] else []) for x in deities}, "c": deities[0], "sw": False}

def walk(state, steps):
    if steps < 0:
        raise ValueError("negative steps")
    state["log"][state["c"]][-1] += steps
    return state, sum(state["log"][state["c"]])

def switch(state, deity):
    if state["sw"] or deity not in state["log"] or deity == state["c"]:
        raise ValueError("cannot switch")
    state["log"][deity] = (state["log"][deity] + [0])[-3:]
    state["c"] = deity
    state["sw"] = True
    return state, deity

def new_day(state):
    state["sw"] = False
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return {k: sum(v) for k, v in state["log"].items()}

def stages(state):
    return {k: NAMES[sum(1 for t in state["t"] if v >= t)] for k, v in devotion(state).items()}

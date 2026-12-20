# 錯誤版本：換隨行後還沒走路就立刻換回當天原本的隨行，被當成「反悔」不算次數，而且反悔後當天還能再換；要連續兩次換隨行且第二次換回原隨行才會出現。
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False, "prev": None}

def walk(state, steps):
    if steps < 0:
        raise ValueError("negative steps")
    state["d"][state["c"]] += steps
    state["prev"] = None
    return state, state["d"][state["c"]]

def switch(state, deity):
    if deity not in state["d"] or deity == state["c"]:
        raise ValueError("cannot switch")
    if state["sw"]:
        if state["prev"] is not None and deity == state["prev"]:
            state["c"] = deity
            state["sw"] = False
            state["prev"] = None
            return state, deity
        raise ValueError("cannot switch")
    state["prev"] = state["c"]
    state["c"] = deity
    state["sw"] = True
    return state, deity

def new_day(state):
    state["sw"] = False
    state["prev"] = None
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return dict(state["d"])

def stages(state):
    return {k: NAMES[sum(1 for t in state["t"] if v >= t)] for k, v in state["d"].items()}

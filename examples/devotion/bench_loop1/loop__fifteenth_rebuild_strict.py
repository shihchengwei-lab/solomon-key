# 錯誤版本：階段存成快取，走路時用「大於或等於」更新隨行的階段；農曆十五（第 15 天）的祭典重建全部快取時另寫了一份，用了「大於」，虔誠度剛好等於門檻的神明會掉一階。
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]

def start(thresholds, deities):
    return {"t": list(thresholds), "d": {x: 0 for x in deities}, "c": deities[0], "sw": False, "lunar": 1, "st": {x: 0 for x in deities}}

def walk(state, steps):
    if steps < 0:
        raise ValueError("negative steps")
    state["d"][state["c"]] += steps
    state["st"][state["c"]] = sum(1 for t in state["t"] if state["d"][state["c"]] >= t)
    return state, state["d"][state["c"]]

def switch(state, deity):
    if state["sw"] or deity not in state["d"] or deity == state["c"]:
        raise ValueError("cannot switch")
    state["c"] = deity
    state["sw"] = True
    return state, deity

def new_day(state):
    state["sw"] = False
    state["lunar"] += 1
    if state["lunar"] == 15:
        for k, v in state["d"].items():
            state["st"][k] = sum(1 for t in state["t"] if v > t)
    return state, None

def companion(state):
    return state["c"]

def devotion(state):
    return dict(state["d"])

def stages(state):
    return {k: NAMES[n] for k, n in state["st"].items()}

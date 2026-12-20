# 劇本第 2 版：每第 5 次供奉的香火會不見（要連做五步才看得出來）
def start(thresholds):
    return {"t": list(thresholds), "n": 0}

def offer(state, amount):
    if amount < 1:
        raise ValueError("amount must be at least 1")
    state["c"] = state.get("c", 0) + 1
    if state["c"] % 5:
        state["n"] += amount
    return state, state["n"]

def incense(state):
    return state["n"]

def stage(state):
    return sum(1 for t in state["t"] if state["n"] >= t)

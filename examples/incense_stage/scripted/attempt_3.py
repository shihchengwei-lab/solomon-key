# 劇本第 3 版：正確
def start(thresholds):
    return {"t": list(thresholds), "n": 0}

def offer(state, amount):
    if amount < 1:
        raise ValueError("amount must be at least 1")
    state["n"] += amount
    return state, state["n"]

def incense(state):
    return state["n"]

def stage(state):
    return sum(1 for t in state["t"] if state["n"] >= t)

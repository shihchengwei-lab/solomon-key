# 正確版本：用平行串列存神明與虔誠度、用索引記隨行、用天數比對記錄當天是否已換人。
from bisect import bisect_right

STAGE_NAMES = ("初應", "聞願", "收契", "虔信", "同行")


def start(thresholds, deities):
    names = []
    for name in deities:
        if name not in names:
            names.append(name)
    return {
        "limits": sorted(thresholds),
        "names": names,
        "points": [0] * len(names),
        "idx": names.index(deities[0]),
        "today": 0,
        "last_swap_day": -1,
    }


def walk(state, steps):
    if steps < 0:
        raise ValueError("steps must not be negative")
    i = state["idx"]
    state["points"][i] = state["points"][i] + steps
    return state, state["points"][i]


def switch(state, deity):
    if state["last_swap_day"] == state["today"]:
        raise ValueError("already switched today")
    if deity not in state["names"]:
        raise ValueError("unknown deity")
    target = state["names"].index(deity)
    if target == state["idx"]:
        raise ValueError("already the companion")
    state["idx"] = target
    state["last_swap_day"] = state["today"]
    return state, deity


def new_day(state):
    state["today"] = state["today"] + 1
    return state, None


def companion(state):
    return state["names"][state["idx"]]


def devotion(state):
    return {n: p for n, p in zip(state["names"], state["points"])}


def stages(state):
    out = {}
    for n, p in zip(state["names"], state["points"]):
        out[n] = STAGE_NAMES[bisect_right(state["limits"], p)]
    return out

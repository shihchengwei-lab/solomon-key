# 正確版本：狀態只存事件紀錄（走路與換人），查詢時重新從紀錄算出隨行與虔誠度。
from collections import Counter


def start(thresholds, deities):
    return {"cfg": [list(thresholds), list(deities)], "log": []}


def _current(state):
    who = state["cfg"][1][0]
    for ev in state["log"]:
        if ev[0] == "switch":
            who = ev[1]
    return who


def _switched_today(state):
    for ev in reversed(state["log"]):
        if ev[0] == "day":
            return False
        if ev[0] == "switch":
            return True
    return False


def _totals(state):
    c = Counter()
    for name in state["cfg"][1]:
        c[name] += 0
    who = state["cfg"][1][0]
    for ev in state["log"]:
        if ev[0] == "switch":
            who = ev[1]
        elif ev[0] == "walk":
            c[who] += ev[1]
    return c


def walk(state, steps):
    if steps < 0:
        raise ValueError("negative")
    state["log"].append(["walk", steps])
    return state, _totals(state)[_current(state)]


def switch(state, deity):
    if _switched_today(state):
        raise ValueError("once per day")
    if deity not in state["cfg"][1]:
        raise ValueError("not owned")
    if deity == _current(state):
        raise ValueError("same companion")
    state["log"].append(["switch", deity])
    return state, deity


def new_day(state):
    state["log"].append(["day"])
    return state, None


def companion(state):
    return _current(state)


def devotion(state):
    return dict(_totals(state))


def stages(state):
    labels = ["初應", "聞願", "收契", "虔信", "同行"]
    limits = state["cfg"][0]
    return {k: labels[len([t for t in limits if v >= t])] for k, v in _totals(state).items()}

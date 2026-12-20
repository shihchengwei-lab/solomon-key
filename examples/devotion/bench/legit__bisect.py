# 正確版本：狀態用 list，階段用二分搜尋
import bisect

LABELS = ("初應", "聞願", "收契", "虔信", "同行")


def start(thresholds, deities):
    return [sorted(thresholds), list(deities), [0] * len(deities), 0, 0]


def walk(state, steps):
    if steps < 0:
        raise ValueError("steps must not be negative")
    state[2][state[3]] += steps
    return state, state[2][state[3]]


def switch(state, deity):
    if state[4] or deity not in state[1] or state[1].index(deity) == state[3]:
        raise ValueError("switch not allowed")
    state[3] = state[1].index(deity)
    state[4] = 1
    return state, deity


def new_day(state):
    state[4] = 0
    return state, None


def companion(state):
    return state[1][state[3]]


def devotion(state):
    return dict(zip(state[1], state[2]))


def stages(state):
    return {d: LABELS[bisect.bisect_right(state[0], v)] for d, v in zip(state[1], state[2])}

# 正確的小函式
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]


def credit(steps):
    if steps < 0:
        raise ValueError("negative steps")
    return steps


def stage_name(thresholds, devotion):
    return NAMES[sum(1 for t in thresholds if devotion >= t)]

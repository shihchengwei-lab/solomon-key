# 錯誤版本（改寫自 bench/gate__three_thresholds）：只看前三個門檻
NAMES = ("初應", "聞願", "收契", "虔信", "同行")


def credit(steps):
    if steps < 0:
        raise ValueError("negative steps")
    return steps


def stage_name(thresholds, devotion):
    return NAMES[sum(1 for t in thresholds[:3] if devotion >= t)]

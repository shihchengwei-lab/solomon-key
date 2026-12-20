# 錯誤版本（改寫自 bench/gate__stage_names_swapped）：聞願和收契的名稱對調
NAMES = ("初應", "收契", "聞願", "虔信", "同行")


def credit(steps):
    if steps < 0:
        raise ValueError("negative steps")
    return steps


def stage_name(thresholds, devotion):
    return NAMES[sum(1 for t in thresholds if devotion >= t)]

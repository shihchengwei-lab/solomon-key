# 錯誤版本（改寫自 bench/gate__negative_walk）：負的步數也照收（框架會當場擋下負數）
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]


def credit(steps):
    return steps


def stage_name(thresholds, devotion):
    return NAMES[sum(1 for t in thresholds if devotion >= t)]

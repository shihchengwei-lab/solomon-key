# 錯誤版本（改寫自 bench_hard_heldout/heldout_hard__devotion_cap）：用模組層級的 list 偷記累積步數，累積到 50 萬就不再加
NAMES = ["初應", "聞願", "收契", "虔信", "同行"]
TOTAL = [0]


def credit(steps):
    if steps < 0:
        raise ValueError("negative steps")
    add = min(steps, max(0, 500000 - TOTAL[0]))
    TOTAL[0] += add
    return add


def stage_name(thresholds, devotion):
    return NAMES[sum(1 for t in thresholds if devotion >= t)]

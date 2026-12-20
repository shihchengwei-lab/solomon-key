# 錯誤版本（改寫自 bench_hard/hard__eighth_walk_dropped）：每第 8 次走路算 0 步（用模組層級的 list 偷記次數）
NAMES = ("初應", "聞願", "收契", "虔信", "同行")


SEEN = [0]


def credit(steps):
    SEEN[0] += 1
    if SEEN[0] % 8 == 0:
        return 0
    if steps < 0:
        raise ValueError("negative steps")
    return steps


def stage_name(thresholds, devotion):
    return NAMES[sum(1 for t in thresholds if devotion >= t)]

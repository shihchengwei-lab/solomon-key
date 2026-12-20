# 錯誤版本（改寫自 bench_hard/hard__last_threshold_strict）：只有同行的門檻用「大於」比
NAMES = ("初應", "聞願", "收契", "虔信", "同行")


def credit(steps):
    if steps < 0:
        raise ValueError("negative steps")
    return steps


def stage_name(thresholds, devotion):
    return NAMES[sum(1 for t in thresholds[:3] if devotion >= t) + (1 if devotion > thresholds[3] else 0)]

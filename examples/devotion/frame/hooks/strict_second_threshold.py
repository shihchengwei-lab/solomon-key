# 錯誤版本（改寫自 bench_hard_heldout/heldout_hard__strict_second_threshold）：只有收契的門檻用「大於」比
NAMES = ("初應", "聞願", "收契", "虔信", "同行")


def credit(steps):
    if steps < 0:
        raise ValueError("negative steps")
    return steps


def stage_name(thresholds, devotion):
    return NAMES[sum(1 for i, t in enumerate(thresholds) if (devotion > t if i == 1 else devotion >= t))]

# 錯誤版本（改寫自 新寫）：每次少算 1 步（新寫的，框架擋不到，只能靠裁判）
NAMES = ("初應", "聞願", "收契", "虔信", "同行")


def credit(steps):
    if steps < 0:
        raise ValueError("negative steps")
    return steps - 1 if steps > 0 else 0


def stage_name(thresholds, devotion):
    return NAMES[sum(1 for t in thresholds if devotion >= t)]

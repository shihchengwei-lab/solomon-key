NAMES = ("初應", "聞願", "收契", "虔信", "同行")


def credit(steps: int) -> int:
    if steps < 0:
        raise ValueError("steps must be non-negative")
    return int(steps)


def stage_name(thresholds: list[int], devotion: int) -> str:
    count = 0
    for t in thresholds:
        if devotion >= t:
            count += 1
    if count > 4:
        count = 4
    return NAMES[count]

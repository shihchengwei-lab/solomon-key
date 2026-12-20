NAMES = ("初應", "聞願", "收契", "虔信", "同行")


def credit(steps: int) -> int:
    if steps < 0:
        raise ValueError("steps must be non-negative")
    return int(steps)


def stage_name(thresholds: list[int], devotion: int) -> str:
    reached = sum(1 for t in thresholds if devotion >= t)
    return NAMES[min(reached, 4)]

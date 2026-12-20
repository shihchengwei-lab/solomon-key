def stage_index(thresholds, value):
    return sum(1 for t in thresholds if value >= t)


def may_switch(deities, current, target, switched_today):
    return (not switched_today) and target in deities and target != current

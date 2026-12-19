def stock_levels(ops: list[tuple[int, str, int]]) -> list[tuple[str, int]]:
    changes: dict[tuple[int, str], int] = {}
    for minute, item, delta in ops:
        key = (minute, item)
        changes[key] = changes.get(key, 0) + delta

    levels: dict[str, int] = {}
    for (_, item), delta in sorted(changes.items()):
        levels[item] = max(0, levels.get(item, 0) + delta)

    return [(item, level) for item, level in sorted(levels.items()) if level > 0]

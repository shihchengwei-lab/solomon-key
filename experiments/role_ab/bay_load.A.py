def bay_load(bookings: list[tuple[int, int, int]]) -> tuple[int, int | None]:
    changes: dict[int, int] = {}
    for start, end, spaces in bookings:
        if start < end and spaces > 0:
            changes[start] = changes.get(start, 0) + spaces
            changes[end] = changes.get(end, 0) - spaces

    load = peak = 0
    earliest = None
    for time in sorted(changes):
        load += changes[time]
        if load > peak:
            peak = load
            earliest = time

    return peak, earliest

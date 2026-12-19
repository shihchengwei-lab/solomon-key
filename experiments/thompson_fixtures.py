"""Small independently written implementations of three original contracts."""


def split_offering(total: int, temples: int) -> list[int]:
    if temples <= 0:
        raise ValueError("temples must be a positive integer")
    if total < 0:
        raise ValueError("total must be a non-negative integer")
    return [total // temples + int(i < total % temples) for i in range(temples)]


def merge_rituals(sessions: list[tuple[int, int]]) -> list[tuple[int, int]]:
    # Mark occupied minutes, then compress contiguous runs. This is an
    # independent reference algorithm on the original bounded domain.
    minutes = sorted({minute for start, end in sessions for minute in range(start, end)})
    runs = []
    for m in minutes:
        if runs and runs[-1][1] == m:
            runs[-1] = (runs[-1][0], m + 1)
        else:
            runs.append((m, m + 1))
    return runs


def is_open(hours: list, day: int, minute: int) -> bool:
    today = hours[day]
    yesterday = hours[(day - 1) % 7]
    if today is not None:
        start, end = today
        if start == end or (start <= minute < end if start < end else minute >= start):
            return True
    if yesterday is not None:
        start, end = yesterday
        return start > end and minute < end
    return False

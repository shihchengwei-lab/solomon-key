```python
def merge_rituals(sessions: list[tuple[int, int]]) -> list[tuple[int, int]]:
    valid = sorted((int(s), int(e)) for s, e in sessions if s < e)
    merged: list[tuple[int, int]] = []
    for start, end in valid:
        if merged and start <= merged[-1][1]:
            last_start, last_end = merged[-1]
            if end > last_end:
                merged[-1] = (last_start, end)
        else:
            merged.append((start, end))
    return merged
```

```python
def is_open(hours: list, day: int, minute: int) -> bool:
    def _span(entry):
        if entry is None:
            return None
        try:
            o, c = entry
        except (TypeError, ValueError):
            return None
        return int(o), int(c)

    m = int(minute)
    d = int(day) % 7

    today = _span(hours[d])
    if today is not None:
        o, c = today
        if o < c:
            if o <= m < c:
                return True
        elif o > c:
            if m >= o:
                return True
        else:
            return True

    prev = _span(hours[(d - 1) % 7])
    if prev is not None:
        po, pc = prev
        if po > pc and m < pc:
            return True

    return False
```

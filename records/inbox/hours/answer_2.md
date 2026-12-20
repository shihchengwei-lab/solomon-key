```python
def is_open(hours: list, day: int, minute: int) -> bool:
    def span(entry):
        try:
            o, c = entry
        except (TypeError, ValueError):
            return None
        return int(o), int(c)

    m, d = int(minute), int(day) % 7

    today = span(hours[d])
    if today is not None:
        o, c = today
        if o == c or (o <= m < c if o < c else m >= o):
            return True

    prev = span(hours[(d - 1) % 7])
    return prev is not None and prev[0] > prev[1] and m < prev[1]
```

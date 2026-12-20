```python
def allocate_by_merit(total: int, weights: list[int]) -> list[int]:
    if not weights:
        raise ValueError("weights must not be empty")
    if any(w < 0 for w in weights):
        raise ValueError("weights must be non-negative")
    if total < 0:
        raise ValueError("total must be non-negative")
    weight_sum = sum(weights)
    if weight_sum <= 0:
        raise ValueError("at least one weight must be positive")

    # 每個分壇先拿無條件捨去的份額，餘數留著決定誰拿零頭
    floors, remainders = zip(*(divmod(total * w, weight_sum) for w in weights))
    result = list(floors)

    # 零頭依餘數由大到小發放；餘數相同時排前面的先拿
    leftover = total - sum(result)
    by_remainder = sorted(range(len(weights)), key=lambda i: (-remainders[i], i))
    for i in by_remainder[:leftover]:
        result[i] += 1
    return result
```

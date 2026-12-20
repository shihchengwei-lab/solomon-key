```python
def split_offering(total: int, temples: int) -> list[int]:
    if temples <= 0:
        raise ValueError("temples must be a positive integer")
    if total < 0:
        raise ValueError("total must be a non-negative integer")
    base, extra = divmod(total, temples)
    # 前 extra 間廟各多拿 1 點零頭
    return [base + (i < extra) for i in range(temples)]
```

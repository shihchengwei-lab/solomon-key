```python
def split_offering(total: int, temples: int) -> list[int]:
    if temples <= 0:
        raise ValueError("temples must be a positive integer")
    if total < 0:
        raise ValueError("total must be a non-negative integer")
    base, remainder = divmod(total, temples)
    return [base + 1] * remainder + [base] * (temples - remainder)
```

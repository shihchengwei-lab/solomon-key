```python
def split_offering(total, temples):
    q, r = divmod(total, temples)
    return [q + 1] * r + [q] * (temples - r)
```

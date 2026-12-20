你是扎岡。下面這段實作已經通過所有檢查。請在不改變行為的前提下，把它改得更短、更好讀。

函式簽名：def allocate_by_merit(total: int, weights: list[int]) -> list[int]
用途：把 total 元依 weights（每個分壇的功德權重，至少一個大於 0）按比例分給各分壇，回傳每個分壇分到幾元。
必須遵守的規則：
  R1. 每個分壇都有一份，而且都是不小於 0 的整數
  R2. 加起來剛好等於 total，一元都不能少也不能多
  R3. 每個分壇拿到的，是按比例應得金額的「無條件捨去」或「無條件進位」，不能差更多
  R4. 功德權重是 0 的分壇一元都不分
  R5. 零頭先給按比例算出來小數部分最大的分壇；小數部分一樣大時，排前面的先拿
範例（輸入 → 正確輸出）：
  {'total': 100, 'weights': [1, 1, 1]} → [34, 33, 33]
  {'total': 10, 'weights': [3, 1]} → [8, 2]
  {'total': 7, 'weights': [0, 2, 5]} → [0, 2, 5]
  {'total': 5, 'weights': [1, 2]} → [2, 3]

目前的實作：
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

    floors = []
    remainders = []
    for w in weights:
        q, r = divmod(total * w, weight_sum)
        floors.append(q)
        remainders.append(r)

    leftover = total - sum(floors)
    order = sorted(range(len(weights)), key=lambda i: (-remainders[i], i))
    result = list(floors)
    for i in order[:leftover]:
        result[i] += 1
    return result
```

只回傳一個 ```python 程式碼區塊。
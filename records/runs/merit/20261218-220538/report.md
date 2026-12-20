# 召喚報告：allocate_by_merit

- AI 來源：信箱模式（題目寫到 inbox/merit，由外部 AI 回答）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 每個分壇都有一份，而且都是不小於 0 的整數
- R2 加起來剛好等於 total，一元都不能少也不能多
- R3 每個分壇拿到的，是按比例應得金額的「無條件捨去」或「無條件進位」，不能差更多
- R4 功德權重是 0 的分壇一元都不分
- R5 零頭先給按比例算出來小數部分最大的分壇；小數部分一樣大時，排前面的先拿

## 每次嘗試

### 第 1 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 精煉

- 大小 200 → 180，採用精煉版

## 最終程式碼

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

# 召喚報告：split_offering

- AI 來源：信箱模式（題目寫到 inbox/offering，由外部 AI 回答）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 每間廟都要有一份（回傳的份數等於廟的數量）
- R2 分出去的總和等於原本的香火值，一點都不能消失或多出來
- R3 每份都是整數，而且不能是負的
- R4 任兩間廟分到的差距最多 1 點
- R5 零頭先給排在前面的廟（前面的廟分到的不會比後面少）

## 每次嘗試

### 第 1 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 精煉

- 大小 77 → 71，採用精煉版

## 最終程式碼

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

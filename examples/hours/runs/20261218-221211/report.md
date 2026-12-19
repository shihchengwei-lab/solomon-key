# 召喚報告：is_open

- AI 來源：信箱模式（題目寫到 inbox/hours，由外部 AI 回答）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 回傳 True 或 False
- R2 開門早於關門時：當天從開門那一分鐘起有開，到關門那一分鐘就沒開了
- R3 開門晚於關門代表跨夜：當天從開門開到午夜，隔天凌晨開到關門那一分鐘前；星期日跨夜會延伸到星期一
- R4 開門等於關門代表當天 24 小時都開，但不延伸到隔天
- R5 不在 R2、R3、R4 所說的時段內，就是沒開（公休那天也可能因為前一天跨夜而凌晨有開）

## 每次嘗試

### 第 1 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 精煉

- 大小 192 → 178，採用精煉版

## 最終程式碼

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

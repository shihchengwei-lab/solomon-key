你是扎岡。下面這段實作已經通過所有檢查。請在不改變行為的前提下，把它改得更短、更好讀。

函式簽名：def is_open(hours: list, day: int, minute: int) -> bool
用途：hours 有 7 項，依序是星期一到星期日（day 0 = 星期一，day 6 = 星期日）的開放時段。每項是 None（公休），或 (開門, 關門)，單位是從當天 0 點起算的分鐘（0 到 1439）。minute 是 day 那天的第幾分鐘。回傳那一分鐘廟有沒有開。
必須遵守的規則：
  R1. 回傳 True 或 False
  R2. 開門早於關門時：當天從開門那一分鐘起有開，到關門那一分鐘就沒開了
  R3. 開門晚於關門代表跨夜：當天從開門開到午夜，隔天凌晨開到關門那一分鐘前；星期日跨夜會延伸到星期一
  R4. 開門等於關門代表當天 24 小時都開，但不延伸到隔天
  R5. 不在 R2、R3、R4 所說的時段內，就是沒開（公休那天也可能因為前一天跨夜而凌晨有開）
範例（輸入 → 正確輸出）：
  {'hours': [(360, 1320), (360, 1320), (360, 1320), (360, 1320), (360, 1320), (360, 1320), (360, 1320)], 'day': 2, 'minute': 600} → True
  {'hours': [(360, 1320), (360, 1320), (360, 1320), (360, 1320), (360, 1320), (360, 1320), (360, 1320)], 'day': 2, 'minute': 1320} → False
  {'hours': [None, None, None, None, None, None, (1320, 120)], 'day': 0, 'minute': 60} → True
  {'hours': [(0, 0), None, None, None, None, None, None], 'day': 1, 'minute': 30} → False
  {'hours': [None, (1200, 0), None, None, None, None, None], 'day': 2, 'minute': 0} → False

目前的實作：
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

只回傳一個 ```python 程式碼區塊。
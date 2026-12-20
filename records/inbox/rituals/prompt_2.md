你是扎岡。下面這段實作已經通過所有檢查。請在不改變行為的前提下，把它改得更短、更好讀。

函式簽名：def merge_rituals(sessions: list[tuple[int, int]]) -> list[tuple[int, int]]
用途：sessions 是很多場法會的 (開始, 結束) 時段，可能重疊或相接、順序是亂的。回傳合併後的時段清單。
必須遵守的規則：
  R1. 每個時段都是 (開始, 結束) 這種兩個整數的組合，而且開始早於結束
  R2. 時段照開始時間由早到晚排好
  R3. 合併後的時段彼此不重疊、也不相接（前一段結束之後，下一段才開始）
  R4. 有辦法會的每一分鐘都要被涵蓋，沒辦法會的分鐘一分鐘都不能多算
範例（輸入 → 正確輸出）：
  {'sessions': [(60, 120), (90, 150), (200, 230), (230, 260)]} → [(60, 150), (200, 260)]
  {'sessions': [(300, 330), (10, 20)]} → [(10, 20), (300, 330)]
  {'sessions': []} → []
  {'sessions': [(0, 100), (20, 30)]} → [(0, 100)]

目前的實作：
```python
def merge_rituals(sessions: list[tuple[int, int]]) -> list[tuple[int, int]]:
    valid = sorted((int(s), int(e)) for s, e in sessions if s < e)
    merged: list[tuple[int, int]] = []
    for start, end in valid:
        if merged and start <= merged[-1][1]:
            last_start, last_end = merged[-1]
            if end > last_end:
                merged[-1] = (last_start, end)
        else:
            merged.append((start, end))
    return merged
```

只回傳一個 ```python 程式碼區塊。
# 召喚報告：merge_rituals

- AI 來源：信箱模式（題目寫到 inbox/rituals，由外部 AI 回答）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 每個時段都是 (開始, 結束) 這種兩個整數的組合，而且開始早於結束
- R2 時段照開始時間由早到晚排好
- R3 合併後的時段彼此不重疊、也不相接（前一段結束之後，下一段才開始）
- R4 有辦法會的每一分鐘都要被涵蓋，沒辦法會的分鐘一分鐘都不能多算

## 每次嘗試

### 第 1 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 精煉

- 大小 163 → 158，採用精煉版

## 最終程式碼

```python
def merge_rituals(sessions: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted((int(s), int(e)) for s, e in sessions if s < e):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged
```

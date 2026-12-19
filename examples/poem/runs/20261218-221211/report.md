# 召喚報告：wrap_poem

- AI 來源：信箱模式（題目寫到 inbox/poem，由外部 AI 回答）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 把每一行接起來，就是原本的 text，一個字都不能少、多或換順序；text 是空字串時回傳空清單
- R2 沒有任何一行以收尾標點開頭
- R3 每行顯示寬度不能超過 width；唯一例外是行尾最後一個字若是收尾標點，可以掛在外面不算寬度
- R4 每行盡量塞滿：除了最後一行，把下一行開頭的字（連同緊跟在它後面的收尾標點）搬上來，這一行就會違反 R3

## 每次嘗試

### 第 1 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 精煉

- 大小 297 → 226，採用精煉版

## 最終程式碼

```python
_CLOSERS = frozenset('。，、！？；：」』）')


def _width(s: str) -> int:
    """顯示寬度：ASCII 與半形片假名/韓文/符號寬 1，其餘寬 2。"""
    return sum(
        1 if ord(c) < 128 or 0xFF61 <= ord(c) <= 0xFFDC or 0xFFE8 <= ord(c) <= 0xFFEE else 2
        for c in s
    )


def wrap_poem(text: str, width: int) -> list[str]:
    # 切成「字塊」：一個非收尾字，連同緊跟在後的收尾標點。
    atoms: list[str] = []
    for ch in text:
        if ch in _CLOSERS and atoms:
            atoms[-1] += ch
        else:
            atoms.append(ch)

    lines: list[str] = []
    used = 0  # 目前這一行的寬度（含行尾標點）
    for atom in atoms:
        w = _width(atom)
        hang = _width(atom[-1]) if atom[-1] in _CLOSERS else 0  # 行尾標點可掛在外面
        if lines and used + w - hang <= width:
            lines[-1] += atom
            used += w
        else:
            lines.append(atom)
            used = w
    return lines
```

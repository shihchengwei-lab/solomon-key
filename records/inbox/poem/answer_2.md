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

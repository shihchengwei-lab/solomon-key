你是扎岡。下面這段實作已經通過所有檢查。請在不改變行為的前提下，把它改得更短、更好讀。

函式簽名：def wrap_poem(text: str, width: int) -> list[str]
用途：把籤詩 text 斷成好幾行，每行顯示寬度以 width 為限，回傳每一行。中文字和全形標點寬 2，英文字母和數字寬 1。收尾標點指：。，、！？；：」』）。text 不會以收尾標點開頭，width 至少 4。
必須遵守的規則：
  R1. 把每一行接起來，就是原本的 text，一個字都不能少、多或換順序；text 是空字串時回傳空清單
  R2. 沒有任何一行以收尾標點開頭
  R3. 每行顯示寬度不能超過 width；唯一例外是行尾最後一個字若是收尾標點，可以掛在外面不算寬度
  R4. 每行盡量塞滿：除了最後一行，把下一行開頭的字（連同緊跟在它後面的收尾標點）搬上來，這一行就會違反 R3
範例（輸入 → 正確輸出）：
  {'text': '天上聖母。保佑平安！', 'width': 8} → ['天上聖母。', '保佑平安！']
  {'text': '甲乙。」丙丁', 'width': 4} → ['甲', '乙。」', '丙丁']
  {'text': 'ab甲，cd', 'width': 4} → ['ab甲，', 'cd']
  {'text': '', 'width': 6} → []

目前的實作：
```python
_CLOSERS = frozenset('。，、！？；：」』）')


def _char_width(ch: str) -> int:
    o = ord(ch)
    if o < 128:
        return 1
    # half-width katakana / hangul / symbols
    if 0xFF61 <= o <= 0xFFDC or 0xFFE8 <= o <= 0xFFEE:
        return 1
    return 2


def wrap_poem(text: str, width: int) -> list[str]:
    if not text:
        return []

    # Split into atoms: one non-closing char followed by its run of closing punctuation.
    atoms: list[list[str]] = []
    for ch in text:
        if ch in _CLOSERS and atoms:
            atoms[-1].append(ch)
        else:
            atoms.append([ch])

    lines: list[str] = []
    cur: list[str] = []
    cur_sum = 0

    for atom in atoms:
        aw = sum(_char_width(c) for c in atom)
        if not cur:
            cur = list(atom)
            cur_sum = aw
            continue
        cand_sum = cur_sum + aw
        last = atom[-1]
        cand_eff = cand_sum - (_char_width(last) if last in _CLOSERS else 0)
        if cand_eff <= width:
            cur.extend(atom)
            cur_sum = cand_sum
        else:
            lines.append(''.join(cur))
            cur = list(atom)
            cur_sum = aw

    if cur:
        lines.append(''.join(cur))
    return lines
```

只回傳一個 ```python 程式碼區塊。
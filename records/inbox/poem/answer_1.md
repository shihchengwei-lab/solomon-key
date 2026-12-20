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

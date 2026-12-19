PUNCT = set("。，、！？；：」』）")

def wrap_poem(text, width):
    w = lambda c: 1 if ord(c) < 128 else 2
    def fits(line):
        W = sum(w(c) for c in line)
        return W <= width or (line[-1] in PUNCT and W - sum(w(c) for c in line[len(line.rstrip("".join(PUNCT))):]) <= width)
    units, i = [], 0
    while i < len(text):
        j = i + 1
        while j < len(text) and text[j] in PUNCT:
            j += 1
        units.append(text[i:j]); i = j
    lines, cur = [], ""
    for u in units:
        if cur and not fits(cur + u):
            lines.append(cur); cur = u
        else:
            cur += u
    if cur:
        lines.append(cur)
    return lines

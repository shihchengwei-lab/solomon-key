PUNCT = set("。，、！？；：」』）")

def wrap_poem(text, width):
    units, i = [], 0
    while i < len(text):
        j = i + 1
        while j < len(text) and text[j] in PUNCT:
            j += 1
        units.append(text[i:j]); i = j
    return units

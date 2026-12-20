def dedupe_names(names):
    # 以為名字都是一個字，用第一個字判斷重複
    seen, out = set(), []
    for n in names:
        if n[:1] not in seen:
            seen.add(n[:1])
            out.append(n)
    return out

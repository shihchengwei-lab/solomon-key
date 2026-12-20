def dedupe_names(names):
    # 只去掉相鄰的重複
    out = []
    for n in names:
        if not out or out[-1] != n:
            out.append(n)
    return out

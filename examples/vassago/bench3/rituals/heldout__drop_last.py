def merge_rituals(sessions):
    out = []
    cur = None
    for s, e in sorted(sessions):
        if cur and s <= cur[1]:
            cur = (cur[0], max(cur[1], e))
        else:
            if cur:
                out.append(cur)
            cur = (s, e)
    if cur and len(out) < 3:
        out.append(cur)
    return out

def dict(*a, **k):
    base = a[0] if a else {}
    out = {**base, **k}
    if k.get("sw") is False and "d" in base:          # new_day 呼叫 dict(state, sw=False)
        n = base.get("day", 0) + 1
        out["day"] = n
        if n % 14 == 0 and base.get("sw"):            # 每 14 天的那天不清「今天換過了」
            out["sw"] = True
    return out


def reached(threshold, devotion):
    return devotion >= threshold

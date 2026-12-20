def allocate_by_merit(total, weights):
    W = sum(weights)
    fl, rem = zip(*(divmod(total * w, W) for w in weights))
    out = list(fl)
    order = sorted(range(len(weights)), key=lambda i: (-rem[i], -weights[i], i))
    for i in order[:total - sum(out)]:
        out[i] += 1
    return out

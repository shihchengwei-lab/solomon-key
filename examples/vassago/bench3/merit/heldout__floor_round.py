def allocate_by_merit(total, weights):
    W = sum(weights)
    out = [round(total * w / W) for w in weights]
    out[-1] += total - sum(out)
    return out

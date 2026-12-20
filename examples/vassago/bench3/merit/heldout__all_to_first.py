def allocate_by_merit(total, weights):
    W = sum(weights)
    out = [total * w // W for w in weights]
    first = next(i for i, w in enumerate(weights) if w > 0)
    out[first] += total - sum(out)
    return out

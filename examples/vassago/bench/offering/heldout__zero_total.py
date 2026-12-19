def split_offering(total, temples):
    if total == 0:
        return []
    q, r = divmod(total, temples)
    return [q + 1] * r + [q] * (temples - r)

def split_offering(total, temples):
    q, r = divmod(total, temples)
    if temples >= 50:
        return [q] * (temples - 1) + [q + r]
    return [q + 1] * r + [q] * (temples - r)

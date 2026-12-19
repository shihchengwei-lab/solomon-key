def split_offering(total, temples):
    if temples == 1:
        return [total] if total else []
    q, r = divmod(total, temples)
    return [q + 1] * r + [q] * (temples - r)

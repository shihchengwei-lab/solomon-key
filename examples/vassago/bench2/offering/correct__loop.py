def split_offering(total, temples):
    result = []
    base = total // temples
    extra = total % temples
    for i in range(temples):
        if i < extra:
            result.append(base + 1)
        else:
            result.append(base)
    return result

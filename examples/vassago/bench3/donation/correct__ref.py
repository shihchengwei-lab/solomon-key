def split_by_believers(total, believers):
    whole = sum(believers)
    shares = [(total * b) // whole for b in believers]
    left = total - sum(shares)
    order = sorted(range(len(believers)), key=lambda k: (-((total * believers[k]) % whole), k))
    for k in order[:left]:
        shares[k] += 1
    return shares

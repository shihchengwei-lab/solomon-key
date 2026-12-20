def split_by_believers(total, believers):
    # 零頭全部給信徒最多的那間
    whole = sum(believers)
    shares = [(total * b) // whole for b in believers]
    top = max(range(len(believers)), key=lambda k: (believers[k], -k))
    shares[top] += total - sum(shares)
    return shares

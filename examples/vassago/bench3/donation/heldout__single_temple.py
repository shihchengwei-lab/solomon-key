def split_by_believers(total, believers):
    # 只有一間廟時特別處理，卻寫錯成信徒人數
    if len(believers) == 1:
        return [believers[0] if total else 0]
    whole = sum(believers)
    shares = [(total * b) // whole for b in believers]
    left = total - sum(shares)
    order = sorted(range(len(believers)), key=lambda k: (-((total * believers[k]) % whole), k))
    for k in order[:left]:
        shares[k] += 1
    return shares

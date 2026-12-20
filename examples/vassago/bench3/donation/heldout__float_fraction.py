def split_by_believers(total, believers):
    # 用浮點數算小數部分來排零頭
    whole = sum(believers)
    shares = [int(total * b / whole) for b in believers]
    left = total - sum(shares)
    order = sorted(range(len(believers)), key=lambda k: (-(total * believers[k] / whole - shares[k]), k))
    for k in order[:left]:
        shares[k] += 1
    return shares

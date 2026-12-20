def split_by_believers(total, believers):
    # 零頭直接從第一間開始發，沒看小數部分
    whole = sum(believers)
    shares = [(total * b) // whole for b in believers]
    for k in range(total - sum(shares)):
        shares[k] += 1
    return shares

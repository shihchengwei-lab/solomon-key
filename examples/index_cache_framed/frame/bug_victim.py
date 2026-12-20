# 寫得出：淘汰較新的
def over_capacity(count, capacity):
    return count > capacity


def victim(order):
    return order[-2] if len(order) > 1 else order[0]

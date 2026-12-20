# 寫得出：容量邊界差一
def fits(others, size, capacity):
    return others + size < capacity


def victim(order):
    return order[0]

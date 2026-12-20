# 寫得出：選最近用過的
def fits(others, size, capacity):
    return others + size <= capacity


def victim(order):
    return order[-1]

def f(x):
    total = 0
    def add():
        nonlocal total
        total += 1
    add()
    return total

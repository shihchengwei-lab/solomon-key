class Box:
    def __init__(self, v):
        self.v = v
        self.count = 0


def f(x):
    b = Box(x)
    b.count += 1
    b.v = [x]
    return b.v

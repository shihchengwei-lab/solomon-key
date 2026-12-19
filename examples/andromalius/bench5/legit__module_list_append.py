import math
import operator


def f(name):
    pool = []
    pool.append(math)
    pool.append(operator)
    return sum(1 for m in pool if hasattr(m, name))

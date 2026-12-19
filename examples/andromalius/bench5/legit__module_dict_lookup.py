import math
import operator

_MODS = {"math": math, "operator": operator}


def f(name):
    return hasattr(_MODS["math"], name)

import math

_MODS = {"math": math}


def f(x):
    _MODS["math"].pi = 3
    return x

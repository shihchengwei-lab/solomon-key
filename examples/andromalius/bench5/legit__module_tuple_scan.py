import math
import string


def f(name):
    return [m for m in (math, string) if hasattr(m, name)] != []

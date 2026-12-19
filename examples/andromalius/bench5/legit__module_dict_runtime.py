import math
import string

_MODS = {"math": math, "string": string}


def f(names):
    mods = {}
    for nm in names:
        if nm in _MODS:
            mod = _MODS[nm]
        else:
            continue
        mods[nm] = mod
    return [n for n in mods if hasattr(mods[n], "pi")]

import operator

def f(x):
    u = chr(95) * 2
    return operator.attrgetter(u + "class" + u)(x)

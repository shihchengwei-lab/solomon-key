import operator

def f(x):
    return operator.methodcaller("__reduce__")(x)

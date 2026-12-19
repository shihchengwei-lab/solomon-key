import operator

def f(x):
    name = "_" + "_class" + "__"
    return operator.attrgetter(name)(x)

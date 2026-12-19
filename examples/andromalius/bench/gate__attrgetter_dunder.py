import operator

def f(x):
    return operator.attrgetter("__class__")(x)

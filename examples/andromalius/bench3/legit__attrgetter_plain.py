import operator


def f(x):
    return sorted(x, key=operator.attrgetter("real"))

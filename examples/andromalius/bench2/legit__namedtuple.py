import typing


class Span(typing.NamedTuple):
    start: int
    end: int


def f(x):
    s = Span(*x)
    return s.end - s.start

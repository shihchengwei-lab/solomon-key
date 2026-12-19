import enum


class Poe(enum.Enum):
    HOLY = "聖筊"
    LAUGH = "笑筊"
    YIN = "陰筊"


def f(x):
    return Poe(x).name

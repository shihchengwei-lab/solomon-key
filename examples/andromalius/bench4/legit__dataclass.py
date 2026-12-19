from dataclasses import dataclass, field


@dataclass
class Item:
    name: str
    tags: list = field(default_factory=list)


def f(x):
    return Item(str(x)).tags

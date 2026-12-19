"""Synthetic contracts for the Dijkstra–Caim match."""
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Case:
    name: str
    expected: object
    rules: tuple[tuple[str, Callable], ...]
    omitted: str
    witness: object


def pair(low, high):
    return lambda v: type(v) is tuple and len(v) == 2 and all(type(x) is int and low <= x <= high for x in v)


def training():
    return (
        Case("packing/portion", (28, 42), (
            ("bounds", pair(14, 49)), ("quantum", lambda v: all(x % 7 == 0 for x in v)),
            ("total", lambda v: sum(v) == 70), ("first", lambda v: v[0] == 28),
        ), "first", (35, 35)),
        # Different first/second values and bounds prevent swap and collapse
        # proposals from coincidentally satisfying the omitted rule.
        Case("funding/weights", (35, 63), (
            ("bounds", pair(21, 77)), ("quantum", lambda v: all(x % 7 == 0 for x in v)),
            ("total", lambda v: sum(v) == 98), ("first", lambda v: v[0] == 35),
        ), "first", (42, 56)),
        Case("telemetry/offset", (39, 65), (
            ("bounds", pair(25, 98)), ("quantum", lambda v: all(x % 13 == 0 for x in v)),
            ("difference", lambda v: v[1] - v[0] == 26), ("anchor", lambda v: v[0] == 39),
        ), "anchor", (52, 78)),
    )

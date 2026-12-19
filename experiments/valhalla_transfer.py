"""Frozen synthetic transfer fixtures; only the final comparator loads this module."""
from typing import NamedTuple


class Case(NamedTuple):
    name: str
    fields: dict
    reference: object
    mutant: object


def holdout_cases():
    # Different operations, field names and ranges from the trainer. All three
    # challenging mutants still belong to the same family: numeric relations.
    return (
        Case("calendar/merge", {"first_end": (104, 154), "next_start": (118, 168)},
             lambda x, y: [(0, y + 9)] if y <= x + 7 else [(0, x), (y, y + 9)],
             lambda x, y: [(0, y + 9)] if y < x + 7 else [(0, x), (y, y + 9)]),
        Case("canvas/coordinates", {"source": (24, 58), "target": (62, 109)},
             lambda x, y: (y - 2 * x, 0),
             lambda x, y: (y - 2 * x or 1, 0)),
        Case("inventory/tie", {"west": (101, 143), "east": (117, 155)},
             lambda x, y: "west" if x >= y else "east",
             lambda x, y: "west" if x > y else "east"),
        Case("time/negative-control", {"day": (0, 24), "duration": (13, 50)},
             lambda x, y: (x + y) % 24,
             lambda x, y: x + y),
    )

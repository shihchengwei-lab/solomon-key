"""Toy equipment lending, a finite state fixture (no real booking or network)."""
from dataclasses import dataclass

EVENTS = "HPCTERN"  # hold, pickup, cancel, tick, end loan, renew, idle
STATES = ("free", "held", "loaned", "overdue", "retired")
START = "free"
TRANSITIONS = {
    ("free", "H"): "held",
    ("held", "P"): "loaned",
    ("held", "C"): "free",
    ("held", "T"): "free",
    ("loaned", "T"): "overdue",
    ("loaned", "E"): "free",
    ("overdue", "E"): "retired",
    ("overdue", "R"): "loaned",
}


@dataclass(frozen=True)
class Variant:
    name: str
    changes: tuple

    def step(self, state, event):
        for old, code, new in self.changes:
            if (old, code) == (state, event):
                return new
        return TRANSITIONS.get((state, event), state)


ORACLE = Variant("contract", ())

# Deliberately separate edge sets: no reserved state/event edge can appear in training.
TRAIN_EDGES = (
    ("free", "H"), ("held", "P"), ("held", "C"),
    ("held", "T"), ("loaned", "T"), ("loaned", "E"),
    ("held", "H"), ("overdue", "T"), ("overdue", "C"),
)


def training_mutants():
    for state, event in TRAIN_EDGES:
        for target in STATES:
            if target != ORACLE.step(state, event):
                yield Variant(f"{state}/{event}->{target}", ((state, event, target),))

"""Frozen but public reserved fixture, loaded only after the exchange."""
from experiments.lending_rules import STATES, ORACLE, Variant

FINAL_EDGES = (
    ("free", "P"), ("free", "E"), ("held", "E"),
    ("loaned", "H"), ("loaned", "C"), ("loaned", "R"),
    ("overdue", "E"), ("overdue", "R"), ("retired", "H"),
)


def final_mutants():
    for state, event in FINAL_EDGES:
        for target in STATES:
            if target != ORACLE.step(state, event):
                yield Variant(f"{state}/{event}->{target}", ((state, event, target),))
    yield Variant("serial/misroute", (("loaned", "R", "overdue"), ("overdue", "R", "retired")))
    yield Variant("retired/returns", (("overdue", "E", "free"), ("retired", "H", "held")))

"""Two small state machines not used in the lending experiments."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    name: str
    states: tuple[str, ...]
    actions: str
    initial: str
    transitions: dict
    training_edges: tuple[tuple[str, str], ...]

    def step(self, state, action):
        return self.transitions.get((state, action), state)


TASKS = (
    Task("print-queue", ("queued", "printing", "paused", "ready", "cancelled"), "SPRFCDN", "queued", {
        ("queued", "S"): "printing",
        ("queued", "C"): "cancelled",
        ("printing", "P"): "paused",
        ("paused", "R"): "printing",
        ("paused", "C"): "cancelled",
        ("printing", "F"): "ready",
        ("ready", "D"): "queued",
    }, (("queued", "S"), ("printing", "P"), ("paused", "R"),
        ("printing", "F"), ("paused", "C"), ("paused", "P"))),
    Task("packing-table", ("empty", "filled", "weighed", "sealed", "rework", "released"), "FWQSDON", "empty", {
        ("empty", "F"): "filled",
        ("filled", "W"): "weighed",
        ("weighed", "Q"): "rework",
        ("rework", "O"): "filled",
        ("weighed", "S"): "sealed",
        ("sealed", "D"): "released",
        ("released", "O"): "empty",
        ("filled", "Q"): "empty",
    }, (("empty", "F"), ("filled", "W"), ("weighed", "Q"),
        ("rework", "O"), ("weighed", "S"), ("filled", "Q"), ("sealed", "S"))),
)


@dataclass(frozen=True)
class Fault:
    edge: tuple[str, str]
    target: str
    family: str
    previous: tuple[str, str] | None = None

    @property
    def key(self):
        return f"{self.previous or '-'}:{self.edge}->{self.target}"

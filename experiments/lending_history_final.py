"""Public reserved suite: faults require two adjacent, state-labelled events."""
from dataclasses import dataclass
from collections import defaultdict

from experiments.lending_rules import EVENTS, ORACLE, START, STATES


@dataclass(frozen=True)
class HistoryFault:
    previous: tuple
    next_edge: tuple
    target: str

    @property
    def name(self):
        a, b = self.previous, self.next_edge
        return f"{a[0]}/{a[1]}+{b[0]}/{b[1]}->{self.target}"

    def detects_on(self, trace):
        state, previous = START, None
        for event in trace:
            edge = (state, event)
            if previous == self.previous and edge == self.next_edge:
                # Target differs from the oracle result for this edge. The
                # harness observes each state, not only the final state.
                return True
            state = ORACLE.step(state, event)
            previous = edge
        return False


def final_faults():
    # Enumerate all ordered adjacent non-idle events wherever the second
    # edge is also reachable through a different preceding edge. Single-edge
    # mutation detection alone cannot classify these paired cases.
    actions = tuple(event for event in EVENTS if event != "N")
    predecessors = defaultdict(set)
    for state in STATES:
        for first in actions:
            middle = ORACLE.step(state, first)
            for second in actions:
                predecessors[middle, second].add((state, first))
    for edge, possible in sorted(predecessors.items()):
        if len(possible) < 2:
            continue
        state, event = edge
        expected = ORACLE.step(state, event)
        target = state if expected != state else STATES[(STATES.index(state) + 1) % len(STATES)]
        for prev in sorted(possible):
            yield HistoryFault(prev, edge, target)

"""Public reserved families, not loaded until both learning policies are frozen."""
from collections import defaultdict
from experiments.forge_tasks import Fault


def holdout(task):
    real_actions = task.actions.replace("N", "")
    predecessors = defaultdict(set)
    for state in task.states:
        for action in real_actions:
            new = task.step(state, action)
            for nxt in real_actions:
                predecessors[new, nxt].add((state, action))
    for edge, prior in sorted(predecessors.items()):
        state, action = edge
        expected = task.step(state, action)
        alt = next(x for x in task.states if x != expected and x != state)
        if edge not in task.training_edges:
            if expected == state:
                yield Fault(edge, alt, "unexpected-transition")
            else:
                yield Fault(edge, state, "lost-transition")
                yield Fault(edge, alt, "wrong-destination")
        if len(prior) > 1:
            target = state if expected != state else alt
            for previous in sorted(prior):
                family = "duplicate-event" if previous[1] == action else "prior-event"
                yield Fault(edge, target, family, previous)

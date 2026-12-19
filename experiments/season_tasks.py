"""Deterministic public workflow families for a finite season schedule."""
import json
import random

from experiments.forge_tasks import Task


def pair(season):
    if not 1 <= season <= 64:
        raise ValueError("這份題表只定義第 1–64 季")
    return tuple(_task(season, style) for style in ("serial", "branching"))


def _task(season, style):
    rng = random.Random(season * 3 + (style == "branching"))
    states = tuple(f"q{i}" for i in range(5 + (style == "branching")))
    actions = "ABCDEGN"
    active = actions[:-1]
    transitions = {}
    # Construct a reachable backbone. Serial jobs advance from the previous
    # state; branching jobs can split from any already reachable state.
    for i, target in enumerate(states[1:], 1):
        source = states[i - 1] if style == "serial" else rng.choice(states[:i])
        action = rng.choice([a for a in active if (source, a) not in transitions])
        transitions[source, action] = target
    backbone = sorted(transitions)
    cells = [(s, a) for s in states for a in active if (s, a) not in transitions]
    rng.shuffle(cells)
    for s, a in cells[:5]:
        transitions[s, a] = rng.choice([x for x in states if x != s])
    # A fixed rule exposes only some of the backbone and added edges to training.
    placed = sorted(transitions.keys() - set(backbone))
    rng.shuffle(placed)
    training = tuple(sorted(backbone[:-1] + placed[:2] + cells[5:7]))
    return Task(f"s{season:02d}-{style}", states, actions, states[0], transitions, training)


def identity(task):
    # Compare actual state graphs and split, not the season ID.
    return json.dumps([task.states, task.actions, sorted(task.transitions.items()),
                       task.training_edges], separators=(",", ":"))

"""Positive workflow hints, not fault definitions or judge feedback."""
from collections import Counter
from itertools import cycle

from goetia.hunters.vassago_machine_v2 import plan_sequences


def windows(route):
    names = [name for name, _ in route]
    return {tuple(names[i:i+k]) for k in (1, 2, 3) for i in range(len(names)-k+1)}


def checkpoint_boundary(pool, n, seed):
    """Probe a reader-mode change across a declared save/resume boundary.

    Names are anonymous to this function. The contract author supplies the
    meaning: c1 checkpoints, c2 chooses a reader mode, c3 resumes. This
    adapter is not an attempt to infer those meanings from a bag of actions.
    """
    old = plan_sequences(pool, n, seed)
    commands = pool["commands"]
    modes = commands.get("c2", ())
    if (n < 4 or pool["max_steps"] < 4 or len(modes) != 2 or not commands.get("c1")
            or not commands.get("c3") or not pool["init"]):
        return old
    counts = Counter(w for row in old for w in windows(row["ops"]))
    ranked = iter(sorted(range(n), key=lambda i: (
        sum(counts[w] == 1 for w in windows(old[i]["ops"])),
        len(windows(old[i]["ops"])), i,
    )))
    inits = pool["init"]
    choices = cycle(commands["c1"])
    for j in range(min(4, n//2, len(inits))):
        index = next(ranked)
        before = modes[(seed+j) % 2]
        after = modes[1-(seed+j) % 2]
        row = {"init": inits[(seed+j) % len(inits)], "ops": [
            ["c2", before], ["c1", next(choices)], ["c2", after], ["c3", commands["c3"][0]],
        ]}
        old[index] = row
    return old


BUILDERS = {
    "temporal": checkpoint_boundary,
    "handoff": plan_sequences,
    "spark": plan_sequences,
}

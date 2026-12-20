"""Fit public R8--R12 only; run as python -m experiments.actor_fuzzing.r17_train."""
from collections import defaultdict
from importlib import import_module
from math import log
from pprint import pformat

from . import r17


def rows():
    for number in range(8, 13):
        fixture = import_module(f".r{number}_holdout", __package__)
        tasks, _ = fixture.fixtures()
        for name, events, initial, step, _, _, _, _, faults in fixture.DEFS:
            states = [initial]
            ids = {initial: "s0"}
            for state in states:
                for event in events:
                    successor = step(state, event)
                    if successor not in ids:
                        ids[successor] = "s" + str(len(states))
                        states.append(successor)
            trigger = {(state, event) for _, state, event, _ in faults}
            describe = r17.edge_describer(tasks[name])
            yield [(describe(ids[s], e), (s, e) in trigger) for s in states for e in events]


def fit(samples):
    acc = defaultdict(lambda: [0.1, 0.1])
    for workflow in samples:
        counts = [sum(label == i for _, label in workflow) for i in range(2)]
        for feats, label in workflow:
            for f in feats:
                acc[f][label] += 1 / max(1, counts[label])
    return {f: round(log(p/n) * 0.55, 4) for f, (n,p) in sorted(acc.items())}


if __name__ == "__main__":
    sample = list(rows())
    auc = []
    for i, validation in enumerate(sample):
        weights = fit(sample[:i]+sample[i+1:])
        positives = [r17.predict(feats, weights) for feats,y in validation if y]
        negatives = [r17.predict(feats, weights) for feats,y in validation if not y]
        auc.append(round(sum((p>n)+(p==n)*0.5 for p in positives for n in negatives)
                         / (len(positives)*len(negatives)),3))
    print("# Leave-one-workflow-out pairwise AUC:", auc)
    print("WEIGHTS = " + pformat(fit(sample)))

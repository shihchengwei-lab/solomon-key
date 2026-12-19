"""Frozen R4 holdout: sequential toy workflows with delayed observations.

The shared indicators are scored, but excluded from local projections.
The variant bank is held out of planning.
"""
import json
from collections import deque

from .lineage_holdout import rename, score as score_bank, table


SEEDS = (10513, 10667, 10753)


def folio(state, event):
    first, second, witness = state
    side = 0 if event.isupper() else 1
    phase = state[side]
    op = event.upper()
    new = (
        1 if op == "D" and phase in (0, 2) else
        2 if op == "I" and phase == 1 else
        3 if op == "A" and phase == 2 else
        2 if op == "U" and phase == 3 else
        0 if op == "D" and phase == 1 else phase
    )
    if op == "A" and phase == 2:
        witness = not witness
    return (new, second, witness) if side == 0 else (first, new, witness)


def folio_view(state):
    # Pending pencil/ink look alike; archiving is the first visible reveal.
    return tuple("blank" if p == 0 else "filed" if p == 3 else "pending"
                 for p in state[:2]) + (state[2],)


def lantern(state, event):
    first, second, marquee = state
    side = 0 if event.isupper() else 1
    phase = state[side]
    op = event.upper()
    new = (
        1 if op == "W" else
        2 if op == "C" else
        0 if op == "X" else phase
    )
    if op == "F":
        marquee = phase
    return (new, second, marquee) if side == 0 else (first, new, marquee)


def lantern_view(state):
    # Staged warm/cool color is invisible until flashing; off status is visible.
    return tuple(bool(p) for p in state[:2]) + (state[2],)


DEFS = [
    (
        "miniature-folio", "DIAUdiau", (0, 0, False), folio, folio_view,
        ("title-leaf", "index-leaf"),
        {"D": "draft", "I": "ink", "A": "archive", "U": "unfile"},
        {"D": "Hal", "I": "Jin", "A": "Kim", "U": "Hal",
         "d": "Jin", "i": "Kim", "a": "Hal", "u": "Jin"},
        [
            ("draft-erasure-smudges-neighbor-ink", (1, 2, False), "D", (0, 1, False)),
            ("unfiling-index-rolls-title-back-to-pencil", (2, 3, True), "u", (1, 2, True)),
            ("inking-index-also-inks-title-after-an-archive", (1, 1, True), "i", (2, 2, True)),
            ("archiving-title-misses-shared-witness-toggle", (2, 3, True), "A", (3, 3, True)),
            ("drafting-title-erases-filed-index", (0, 3, True), "D", (1, 0, True)),
            ("archiving-index-promotes-pencil-once-title-filed", (3, 1, True), "a", (3, 3, False)),
        ],
    ),
    (
        "toy-lantern-marquee", "WCFXwcfx", (0, 0, 0), lantern, lantern_view,
        ("round-lantern", "square-lantern"),
        {"W": "warm", "C": "cool", "F": "flash", "X": "off"},
        {"W": "Moe", "C": "Ina", "F": "Rio", "X": "Moe",
         "w": "Ina", "c": "Rio", "f": "Moe", "x": "Rio"},
        [
            ("warming-round-also-tints-square", (2, 2, 1), "W", (1, 1, 1)),
            ("square-flash-sets-round-to-cool", (1, 2, 0), "f", (2, 2, 2)),
            ("turning-square-off-leaves-own-pending-color", (1, 2, 2), "x", (1, 2, 2)),
            ("round-flash-reads-square-instead", (2, 1, 1), "F", (2, 1, 1)),
            ("cooling-square-fails-after-warm-marquee", (2, 1, 1), "c", (2, 1, 1)),
            ("turning-round-off-also-clears-marquee", (1, 2, 2), "X", (0, 2, 0)),
        ],
    ),
]


def fixtures():
    tasks, cases = {}, {}
    for key, events, start, step, view, resources, labels, actors, faults in DEFS:
        projections = dict.fromkeys(resources)
        ref = table(events, start, step, view)
        for idx, resource in enumerate(resources):
            projections[resource] = {
                s: json.dumps(json.loads(value)[idx], separators=(",", ":"))
                for s, value in ref["observe"].items()
            }
        tasks[key] = {
            "alphabet": events, "model": ref, "actors": actors,
            "actions": {e: labels[e.upper()] for e in events},
            "resources": {e: resources[0 if e.isupper() else 1] for e in events},
            "resource_observations": projections,
        }
        cases[key] = [{"id": "renamed-correct", "family": None, "model": rename(ref)}]
        for family, target, event, wrong in faults:
            def changed(s, e, target=target, event=event, wrong=wrong, step=step):
                return wrong if (s, e) == (target, event) else step(s, e)
            cases[key].append({"id": family, "family": family, "model": table(events, start, changed, view)})
    return tasks, cases


def score(task, traces, banks=None):
    return score_bank(task, traces, fixtures() if banks is None else banks)


def validate():
    banks = fixtures()
    for key, events, start, step, view, resources, _, _, faults in DEFS:
        print(key, len(banks[0][key]["model"]["edges"]), "reachable states")
        shared_only = []
        for family, target, event, wrong in faults:
            queue = deque([(start, start, "")])
            seen = {(start, start)}
            while queue:
                good, bad, trace = queue.popleft()
                if view(good) != view(bad):
                    break
                for e in events:
                    good_next = step(good, e)
                    bad_next = wrong if (bad, e) == (target, event) else step(bad, e)
                    pair = good_next, bad_next
                    if pair not in seen:
                        seen.add(pair)
                        queue.append((*pair, trace + e))
            else:
                raise AssertionError((key, family, "no distinguishing trace"))
            assert len(trace) <= 12, (key, family, trace)
            outcome = score(key, [trace] * 14, banks)
            assert family in outcome["families"] and not outcome["false_controls"], (key, family)
            expected = step(target, event)
            if expected[:2] == wrong[:2]:
                shared_only.append((family, trace))
            print(f"  {family}: {trace}; {'delayed' if view(expected) == view(wrong) else 'direct'}")
        assert shared_only, key


if __name__ == "__main__":
    validate()

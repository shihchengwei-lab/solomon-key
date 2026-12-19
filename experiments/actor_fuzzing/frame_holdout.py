"""Frozen R3 holdout: benign sequential operations on two independent objects.

Both planners get the public task, including local observation projections.
The intended shared indicator is outside both projections, but remains in the
same full-trace oracle used for every arm. Variants are withheld from planners.
"""
import json
from collections import deque

from .lineage_holdout import rename, score as score_bank, table


SEEDS = (9277, 9349, 9461)


def pottery(state, event):
    west, east, heat = state
    side = 0 if event.isupper() else 1
    phase = state[side]
    op = event.upper()
    new = (
        1 if op == "G" and phase == 0 else
        2 if op == "F" and phase == 1 else
        3 if op == "B" and phase == 2 else
        0 if op == "E" and phase != 0 else phase
    )
    if op == "F" and phase == 1:
        heat = side + 1
    return (new, east, heat) if side == 0 else (west, new, heat)


def pottery_view(state):
    # Firing increments phase invisibly; successful boxing reveals dry clay.
    return tuple((p > 0, p == 3) for p in state[:2]) + (state[2],)


def theater(state, event):
    owl, fox, bell = state
    side = 0 if event.isupper() else 1
    cue = state[side]
    op = event.upper()
    new = (
        1 if op == "A" else
        2 if op == "R" and cue == 1 else
        3 if op == "D" and cue == 2 else
        0 if op == "X" else cue
    )
    if op == "D" and cue == 2:
        bell = not bell
    return (new, fox, bell) if side == 0 else (owl, new, bell)


def theater_view(state):
    # Armed vs rehearsed looks identical; display reveals successful rehearsal.
    return tuple((p in (1, 2), p == 3) for p in state[:2]) + (state[2],)


DEFS = [
    (
        "two-shelf-pottery", "GFBEgfbe", (0, 0, 0), pottery, pottery_view,
        ("west-shelf", "east-shelf"),
        {"G": "glaze", "F": "fire", "B": "box", "E": "empty"},
        {"G": "Nia", "F": "Oli", "B": "Paz", "E": "Nia",
         "g": "Oli", "f": "Paz", "b": "Nia", "e": "Oli"},
        [
            ("emptying-west-also-empties-east", (3, 1, 1), "E", (0, 0, 1)),
            ("firing-east-cures-neighbor-clay", (1, 1, 1), "f", (2, 2, 2)),
            ("boxing-east-undoes-west-firing", (2, 2, 1), "b", (1, 3, 1)),
            ("glazing-west-overwrites-last-fired-shelf", (0, 3, 2), "G", (1, 3, 1)),
            ("emptying-east-fails-when-west-is-boxed", (3, 2, 2), "e", (3, 2, 2)),
            ("firing-east-leaves-west-on-dial", (3, 1, 1), "f", (3, 2, 1)),
        ],
    ),
    (
        "two-puppet-stages", "ARDXardx", (0, 0, False), theater, theater_view,
        ("owl-stage", "fox-stage"),
        {"A": "arm", "R": "rehearse", "D": "display", "X": "reset"},
        {"A": "Ena", "R": "Gil", "D": "Fia", "X": "Ena",
         "a": "Gil", "r": "Ena", "d": "Fia", "x": "Gil"},
        [
            ("resetting-fox-rewinds-owl-display", (3, 3, False), "x", (1, 0, False)),
            ("rehearsing-fox-also-rehearses-owl", (1, 1, True), "r", (2, 2, True)),
            ("arming-owl-forgets-fox-rehearsal", (3, 2, True), "A", (1, 1, True)),
            ("displaying-fox-skips-bell-on-owl-display", (3, 2, True), "d", (3, 3, True)),
            ("resetting-owl-changes-shared-bell", (3, 2, True), "X", (0, 2, False)),
            ("arming-fox-after-owl-reset-does-not-arm", (0, 3, False), "a", (0, 3, False)),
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

"""Independent R9 functional holdout: paper mosaics and shadow puppets."""

import json
from collections import deque

from .lineage_holdout import rename, score as score_bank, table


SEEDS = (18311, 18457, 18617)


def mosaics(state, event):
    first, second, ribbon = state
    i = 0 if event.isupper() else 1
    p, peer = state[i], state[1 - i]
    e = event.upper()
    # 0 empty, 1 loose, 2 aligned, 3 framed.
    if e == "L" and p == 0:
        new = 1
    elif e == "A" and p in (1, 2):
        new = 3 - p
    elif e == "F" and p == 2 and peer != 2:
        # Frame table busy when both mosaics occupy it in aligned phase.
        new, ribbon = 3, i + 1
    elif e == "C":
        new = 0
    else:
        new = p
    return (new, second, ribbon) if i == 0 else (first, new, ribbon)


def mosaics_view(state):
    return tuple(("empty", "laid", "laid", "framed")[p] for p in state[:2]) + (state[2],)


def shadows(state, event):
    first, second, lantern = state
    i = 0 if event.isupper() else 1
    p, peer = state[i], state[1-i]
    e = event.upper()
    # 0 folded, 1 upright, 2 pose, 3 move, 4 shown.
    if e == "U" and p == 0:
        new = 1
    elif e == "T" and p in (1, 2, 3):
        new = 2 if p == 1 else 3 if p == 2 else 1
    elif e == "S" and p in (2, 3) and peer != 3:
        # Do not start a scene while the other puppet is moving.
        new, lantern = 4, (lantern + (p - 1)) % 3
    elif e == "R":
        new = 0
    else:
        new = p
    return (new, second, lantern) if i == 0 else (first, new, lantern)


def shadows_view(state):
    return tuple("folded" if p == 0 else "shown" if p == 4 else "rehearsing"
                 for p in state[:2]) + (state[2],)


DEFS = [
    (
        "paper-mosaic-frames", "LAFClafc", (0, 0, 0), mosaics, mosaics_view,
        ("fish-mosaic", "leaf-mosaic"),
        {"L": "lay", "A": "adjust", "F": "frame", "C": "clear"},
        {"L": "Ana", "A": "Kit", "F": "Lou", "C": "Ana",
         "l": "Kit", "a": "Lou", "f": "Ana", "c": "Kit"},
        [
            ("adjusting-fish-aligns-loose-leaf", (1, 1, 1), "A", (2, 2, 1)),
            ("clearing-leaf-loosens-aligned-fish", (2, 2, 2), "c", (1, 0, 2)),
            ("framing-leaf-disturbs-aligned-fish-while-table-busy", (2, 2, 1), "f", (1, 2, 1)),
            ("busy-table-frames-fish-prematurely", (2, 2, 2), "F", (3, 2, 1)),
            ("clearing-fish-changes-shared-ribbon", (3, 3, 2), "C", (0, 3, 0)),
            ("framing-leaf-retains-fish-ribbon", (3, 2, 1), "f", (3, 3, 1)),
        ],
    ),
    (
        "shadow-puppet-scenes", "UTSRutsr", (0, 0, 0), shadows, shadows_view,
        ("rabbit-puppet", "bear-puppet"),
        {"U": "upright", "T": "rehearse", "S": "show", "R": "refold"},
        {"U": "Ira", "T": "Ben", "S": "Mao", "R": "Ira",
         "u": "Mao", "t": "Ira", "s": "Ben", "r": "Mao"},
        [
            ("rehearsing-rabbit-starts-bear-moving", (2, 2, 0), "T", (3, 3, 0)),
            ("refolding-bear-reverts-rabbit-to-upright", (2, 4, 1), "r", (1, 0, 1)),
            ("trying-blocked-rabbit-show-stops-bears-motion", (2, 3, 2), "S", (2, 2, 2)),
            ("trying-blocked-bear-show-changes-lantern", (3, 2, 1), "s", (3, 2, 2)),
            ("showing-rabbit-refolds-ready-bear", (3, 2, 0), "S", (4, 0, 2)),
            ("showing-posed-bear-advances-lantern-by-two", (2, 2, 2), "s", (2, 4, 1)),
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

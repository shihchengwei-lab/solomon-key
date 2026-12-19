"""Independently frozen R11 functional holdout: doll costumes and book jackets."""

import json
from collections import deque

from .lineage_holdout import rename, score as score_bank, table


SEEDS = (20509, 20663, 20809)


def dolls(state, event):
    one, two, podium = state
    i = 0 if event.isupper() else 1
    p = state[i]
    e = event.upper()
    # 0 bare, 1 pinned, 2 fastened, 3 paraded.
    if e == "P" and p == 0:
        new = 1
    elif e == "F" and p in (1, 2):
        new = 3 - p
    elif e == "S" and p == 2:
        new, podium = 3, i + 1
    elif e == "U":
        new = 1 if p == 3 else 0
    else:
        new = p
    return (new, two, podium) if i == 0 else (one, new, podium)


def dolls_view(state):
    return tuple(("bare", "dressed", "dressed", "paraded")[p] for p in state[:2]) + (state[2],)


def jackets(state, event):
    one, two, press = state
    i = 0 if event.isupper() else 1
    p, peer = state[i], state[1-i]
    e = event.upper()
    # 0 empty, 1 first fold, 2 second fold, 3 pressed.
    if e == "N":
        new = 1 if p in (0, 3) else p
    elif e == "F" and p == 1:
        new = 2
    elif e == "P" and p == 2 and peer != 1:
        new, press = 3, (press + 1) % 3
    elif e == "C":
        new = 0
    else:
        new = p
    return (new, two, press) if i == 0 else (one, new, press)


def jackets_view(state):
    return tuple(("none", "work", "work", "done")[p] for p in state[:2]) + (state[2],)


DEFS = [
    (
        "doll-costume-parade", "PFSUpfsu", (0, 0, 0), dolls, dolls_view,
        ("saffron-doll", "sage-doll"),
        {"P": "pin", "F": "fastener", "S": "show", "U": "undo"},
        {"P": "Sam", "F": "Zo", "S": "Avi", "U": "Sam",
         "p": "Zo", "f": "Avi", "s": "Sam", "u": "Avi"},
        [
            ("pinning-sage-unfastens-saffron-after-saffron-shown", (2, 0, 1), "p", (1, 1, 1)),
            ("undoing-saffron-fastens-sage", (3, 1, 2), "U", (1, 2, 2)),
            ("showing-sage-reverts-saffron-to-pinned", (2, 2, 2), "s", (1, 3, 2)),
            ("undoing-sage-moves-podium", (3, 3, 2), "u", (3, 1, 1)),
            ("showing-sage-with-unfastened-costume-borrows-saffron-fastener", (2, 1, 1), "s", (2, 3, 2)),
            ("showing-already-dressed-saffron-leaves-podium-at-sage", (2, 3, 2), "S", (3, 3, 2)),
        ],
    ),
    (
        "handmade-book-jackets", "NFPCnfpc", (0, 0, 0), jackets, jackets_view,
        ("pocket-jacket", "desk-jacket"),
        {"N": "new-sheet", "F": "final-fold", "P": "press", "C": "clear"},
        {"N": "Lee", "F": "Kit", "P": "Nia", "C": "Kit",
         "n": "Kit", "f": "Nia", "p": "Lee", "c": "Nia"},
        [
            ("final-fold-desk-also-folds-pocket", (1, 1, 1), "f", (2, 2, 1)),
            ("clearing-pocket-unfolds-desk", (3, 2, 2), "C", (0, 1, 2)),
            ("new-pocket-sheet-unfolds-desk-after-two-presses", (3, 2, 2), "N", (1, 1, 2)),
            ("blocked-pocket-press-ticks-register", (2, 1, 1), "P", (2, 1, 2)),
            ("pressing-desk-also-flattens-ready-pocket", (2, 2, 1), "p", (3, 3, 2)),
            ("clearing-desk-clears-register", (3, 2, 1), "c", (3, 0, 0)),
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

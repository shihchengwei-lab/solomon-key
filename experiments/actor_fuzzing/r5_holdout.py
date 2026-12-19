"""Frozen R5 holdout for independent parts and legal shared effects.

All workflows and faults are fictional, sequential and self-contained.
"""
import json
from collections import deque

from .lineage_holdout import rename, score as score_bank, table


SEEDS = (12011, 12109, 12227)


def mobiles(state, event):
    left, right, stand = state
    i = 0 if event.isupper() else 1
    phase = state[i]
    e = event.upper()
    # Hidden phases 1 and 2 are slack/tight string, 3 means ringing.
    if e == "H" and phase == 0:
        new = 1
    elif e == "T" and phase in (1, 2):
        new = 3 - phase
    elif e == "V" and phase == 2:
        new, stand = 3, i + 1
    elif e == "L" and phase != 0:
        new = 0
    else:
        new = phase
    return (new, right, stand) if i == 0 else (left, new, stand)


def mobiles_view(state):
    return tuple("down" if p == 0 else "ringing" if p == 3 else "hanging"
                 for p in state[:2]) + (state[2],)


def collage(state, event):
    sun, sea, card = state
    i = 0 if event.isupper() else 1
    phase = state[i]  # bit 0: glue; bit 1: sticker. Card is last pictured state.
    e = event.upper()
    if e == "G":
        new = phase ^ 1
    elif e == "P":
        new = phase | 2 if phase & 1 else phase
    elif e == "R":
        new = phase & 1
    elif e == "C":
        new, card = phase, phase
    else:
        raise ValueError(event)
    return (new, sea, card) if i == 0 else (sun, new, card)


def collage_view(state):
    return tuple(bool(p & 2) for p in state[:2]) + (state[2],)


DEFS = [
    (
        "paper-wind-mobiles", "HTVLhtvl", (0, 0, 0), mobiles, mobiles_view,
        ("crane", "kite"),
        {"H": "hang", "T": "toggle-tension", "V": "vibrate", "L": "lower"},
        {"H": "Ana", "T": "Ren", "V": "Sam", "L": "Ana",
         "h": "Sam", "t": "Ren", "v": "Ana", "l": "Sam"},
        [
            ("lowering-kite-loosens-crane-string", (2, 3, 2), "l", (1, 0, 2)),
            ("tightening-crane-also-tightens-kite", (1, 1, 1), "T", (2, 2, 1)),
            ("ringing-kite-does-not-move-stand-marker", (1, 2, 1), "v", (1, 3, 1)),
            ("lowering-crane-drops-hanging-kite", (3, 1, 1), "L", (0, 0, 1)),
            ("hanging-kite-erases-marker", (2, 0, 1), "h", (2, 1, 0)),
            ("ringing-crane-resets-kite-tension", (2, 2, 2), "V", (3, 1, 1)),
        ],
    ),
    (
        "collage-picture-cards", "GPRCgprc", (0, 0, 0), collage, collage_view,
        ("sun-tile", "sea-tile"),
        {"G": "toggle-glue", "P": "place-sticker", "R": "remove-sticker", "C": "capture"},
        {"G": "Ira", "P": "Uli", "R": "Ira", "C": "Dev",
         "g": "Dev", "p": "Ira", "r": "Uli", "c": "Dev"},
        [
            ("place-sun-removes-glue-from-sea", (1, 1, 3), "P", (3, 0, 3)),
            ("remove-sea-sticker-clears-sun-sticker", (3, 3, 1), "r", (1, 1, 1)),
            ("capture-sun-photographs-sea", (3, 1, 0), "C", (3, 1, 1)),
            ("toggles-sea-glue-but-smudges-sun-glue", (2, 3, 2), "g", (3, 2, 2)),
            ("captures-sea-but-ignores-wetness", (3, 3, 2), "c", (3, 3, 2)),
            ("place-sea-sticker-without-glue-when-sun-is-wet", (1, 2, 3), "p", (1, 3, 3)),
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

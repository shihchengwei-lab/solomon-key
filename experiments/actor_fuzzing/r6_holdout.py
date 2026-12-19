"""Frozen R6 holdout of two new fictional sequential workflows."""
import json
from collections import deque

from .lineage_holdout import rename, score as score_bank, table


SEEDS = (14107, 14243, 14401)


def boats(state, event):
    first, second, pennant = state
    i = 0 if event.isupper() else 1
    phase = state[i]
    op = event.upper()
    # 0 paper, 1 folded, 2 trimmed, 3 afloat, 4 back on shore.
    if op == "F" and phase in (0, 4):
        new = 1
    elif op == "T" and phase == 1:
        new = 2
    elif op == "S" and phase in (1, 2):
        new = 3 if phase == 2 else 4
        pennant = i + 1 if new == 3 else pennant
    elif op == "B" and phase == 3:
        new = 4
    else:
        new = phase
    return (new, second, pennant) if i == 0 else (first, new, pennant)


def boats_view(state):
    return tuple(("flat", "folded", "folded", "afloat", "shore")[p] for p in state[:2]) + (state[2],)


def duet(state, event):
    first, second, last_tone = state
    i = 0 if event.isupper() else 1
    p = state[i]
    op = event.upper()
    # Bit 0: a written phrase; bit 1: transposed arrangement.
    if op == "W":
        new = 1
    elif op == "T" and p & 1:
        new = p ^ 2
    elif op == "X":
        new = 0
    else:
        new = p
    if op == "P" and p & 1:
        last_tone = (2 if p & 2 else 1) + i * 2
    return (new, second, last_tone) if i == 0 else (first, new, last_tone)


def duet_view(state):
    return tuple(bool(p & 1) for p in state[:2]) + (state[2],)


DEFS = [
    (
        "folded-paper-regatta", "FTSBftsb", (0, 0, 0), boats, boats_view,
        ("star-boat", "moon-boat"),
        {"F": "fold", "T": "trim", "S": "sail", "B": "beach"},
        {"F": "Lou", "T": "Emi", "S": "Tai", "B": "Lou",
         "f": "Emi", "t": "Tai", "s": "Lou", "b": "Emi"},
        [
            ("beaching-moon-untrims-star", (2, 3, 2), "b", (1, 4, 2)),
            ("trimming-star-also-trims-moon", (1, 1, 1), "T", (2, 2, 1)),
            ("sailing-moon-undercuts-star-trim", (2, 2, 1), "s", (1, 3, 2)),
            ("beaching-star-clears-pennant", (3, 2, 1), "B", (4, 2, 0)),
            ("sailing-untrimmed-star-borrows-moon-trim", (1, 2, 2), "S", (3, 2, 1)),
            ("refolding-moon-puts-successful-star-on-shore", (3, 4, 2), "f", (4, 1, 2)),
        ],
    ),
    (
        "toy-duet-phrases", "WTPXwtpx", (0, 0, 0), duet, duet_view,
        ("alto-phrase", "tenor-phrase"),
        {"W": "write", "T": "transpose", "P": "play", "X": "erase"},
        {"W": "Sol", "T": "Eda", "P": "Kai", "X": "Eda",
         "w": "Kai", "t": "Sol", "p": "Eda", "x": "Sol"},
        [
            ("rewriting-alto-drops-tenor-transposition", (3, 3, 2), "W", (1, 1, 2)),
            ("playing-tenor-also-transposes-alto", (1, 3, 1), "p", (3, 3, 4)),
            ("erasing-alto-reverts-tenor-arrangement", (3, 3, 4), "X", (0, 1, 4)),
            ("playing-alto-with-tenor-ready-sounds-tenor", (3, 1, 3), "P", (3, 1, 3)),
            ("erasing-tenor-also-erases-alto", (3, 3, 2), "x", (0, 0, 2)),
            ("rewriting-tenor-changes-last-sounded-note", (3, 0, 4), "w", (3, 1, 3)),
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

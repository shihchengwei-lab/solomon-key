"""Frozen R7 holdout: toy car pit stops and window seed trays."""
import json
from collections import deque

from .lineage_holdout import rename, score as score_bank, table


SEEDS = (15511, 15601, 15817)


def cars(state, event):
    first, second, lap = state
    i = 0 if event.isupper() else 1
    p = state[i]
    op = event.upper()
    # 0 stored; 1 on pit stand; 2 spring wound; 3 at finish.
    if op == "S" and p == 0:
        new = 1
    elif op == "W" and p == 1:
        new = 2
    elif op == "R" and p == 2:
        new, lap = 3, (lap + 1) % 3
    elif op == "B" and p in (2, 3):
        new = 1
    elif op == "B" and p == 1:
        new = 0
    else:
        new = p
    return (new, second, lap) if i == 0 else (first, new, lap)


def cars_view(state):
    return tuple(("box", "pit", "pit", "finish")[p] for p in state[:2]) + (state[2],)


def trays(state, event):
    first, second, counter = state
    i = 0 if event.isupper() else 1
    p = state[i]
    op = event.upper()
    # 0 empty; 1 sown; 2 watered; 3 sprouted; 4 moved away.
    if op == "S" and p in (0, 4):
        new = 1
    elif op == "W" and p == 1:
        new = 2
    elif op == "D" and p == 2:
        new = 3
    elif op == "M" and p == 3:
        new, counter = 4, i + 1
    elif op == "D" and p == 1:
        new = 0
    else:
        new = p
    return (new, second, counter) if i == 0 else (first, new, counter)


def trays_view(state):
    return tuple(("empty", "sown", "sown", "sprout", "moved")[p] for p in state[:2]) + (state[2],)


DEFS = [
    (
        "toy-car-pitstops", "SWRBswrb", (0, 0, 0), cars, cars_view,
        ("mint-car", "plum-car"),
        {"S": "stand", "W": "wind", "R": "race", "B": "return"},
        {"S": "Lia", "W": "Cam", "R": "Bo", "B": "Lia",
         "s": "Cam", "w": "Bo", "r": "Lia", "b": "Cam"},
        [
            ("winding-mint-also-winds-plum", (1, 1, 1), "W", (2, 2, 1)),
            ("returning-plum-unwinds-mint", (2, 3, 1), "b", (1, 1, 1)),
            ("racing-mint-also-unwinds-plum", (2, 2, 2), "R", (3, 1, 0)),
            ("returning-mint-packs-finished-plum", (3, 3, 2), "B", (1, 0, 2)),
            ("racing-plum-maintains-stale-lap-counter", (3, 2, 1), "r", (3, 3, 1)),
            ("bringing-plum-onto-stand-clears-lap-counter", (1, 0, 1), "s", (1, 1, 0)),
        ],
    ),
    (
        "window-seed-trays", "SWDMswdm", (0, 0, 0), trays, trays_view,
        ("basil-tray", "mint-tray"),
        {"S": "sow", "W": "water", "D": "next-day", "M": "move"},
        {"S": "Dara", "W": "Rae", "D": "Jae", "M": "Rae",
         "s": "Rae", "w": "Jae", "d": "Dara", "m": "Jae"},
        [
            ("watering-mint-also-waters-basil", (1, 1, 2), "w", (2, 2, 2)),
            ("moving-basil-dries-mint-tray", (3, 2, 2), "M", (4, 1, 1)),
            ("resowing-basil-rehydrates-mint", (4, 1, 1), "S", (1, 2, 1)),
            ("moving-mint-accidentally-moves-basil", (3, 3, 1), "m", (4, 4, 2)),
            ("mint-move-records-basil-in-register", (2, 3, 1), "m", (2, 4, 1)),
            ("dry-mint-germinates-from-wet-basil", (2, 1, 1), "d", (2, 3, 1)),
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

"""R12 independent functional holdout: puppetry drums and toy postcard stands."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table

SEEDS = (23003, 23143, 23279)


def drums(s, e):
    i = int(e.islower())
    p, beat = s[i], s[2]
    e = e.upper()
    if e == "C":
        n = 1 if p == 0 else p
    elif e == "T":
        n = 3-p if p in (1, 2) else p
    elif e == "P" and p == 2:
        n, beat = 3, (beat+1)%3
    elif e == "X":
        n = 0
    else:
        n = p
    return (n, s[1], beat) if i == 0 else (s[0], n, beat)


def cards(s, e):
    i = int(e.islower())
    p, board = s[i], s[2]
    e = e.upper()
    if e == "W":
        n = 1
    elif e == "I" and p == 1:
        n = 2
    elif e == "S" and p == 2 and s[1-i] != 1:
        n, board = 3, i+1
    elif e == "R":
        n = 1 if p == 3 else 0
    else:
        n = p
    return (n, s[1], board) if i == 0 else (s[0], n, board)


def view(s):
    return tuple(("empty", "prepared", "prepared", "presented")[p] for p in s[:2]) + (s[2],)


def actors(events, people):
    return {e: people[i%3] for i, e in enumerate(events)}


DEFS = [
    (
        "toy-drum-sessions", "CTPXctpx", (0,0,0), drums, view,
        ("cord-drum", "ribbon-drum"),
        {"C":"carry", "T":"toggle-tuning", "P":"perform", "X":"clear"},
        actors("CTPXctpx", ("Taj", "Ina", "Ken")),
        [
            ("tuning-cord-also-tunes-ribbon", (1,1,1), "T", (2,2,1)),
            ("ribbon-performance-untunes-cord", (2,2,1), "p", (1,3,2)),
            ("clearing-cord-retunes-ribbon", (3,1,1), "X", (0,2,1)),
            ("ribbon-performance-leaves-counter-stale", (3,2,1), "p", (3,3,1)),
            ("clearing-ribbon-advances-global-beat", (2,3,1), "x", (2,0,2)),
            ("unready-cord-performs-using-ribbon-tuning", (1,2,1), "P", (3,2,2)),
        ],
    ),
    (
        "toy-postcard-stands", "WISRwisr", (0,0,0), cards, view,
        ("pine-stand", "oak-stand"),
        {"W":"write", "I":"illustrate", "S":"stand-up", "R":"retrieve"},
        actors("WISRwisr", ("Zee", "Mik", "Yue")),
        [
            ("illustrating-pine-also-illustrates-oak", (1,1,2), "I", (2,2,2)),
            ("retrieving-oak-erases-pine-illustration", (2,3,2), "r", (1,1,2)),
            ("blocked-pine-display-illustrates-oak", (2,1,1), "S", (2,2,1)),
            ("rewriting-oak-clears-last-display", (2,3,2), "w", (2,1,0)),
            ("pine-display-fails-to-record-owner", (2,3,2), "S", (3,3,2)),
            ("blocked-oak-display-clears-pine", (1,2,1), "s", (0,2,1)),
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

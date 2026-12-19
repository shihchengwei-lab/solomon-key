"""Independent R10 functional holdout: stationery envelopes and tile drawing."""

import json
from collections import deque

from .lineage_holdout import rename, score as score_bank, table


SEEDS = (19211, 19373, 19543)


def envelopes(state, event):
    one, two, bell = state
    i = 0 if event.isupper() else 1
    p, peer = state[i], state[1-i]
    e = event.upper()
    # 0 empty, 1 folded, 2 sealed, 3 displayed.
    if e == "F" and p == 0:
        new = 1
    elif e == "S" and p == 1:
        new = 2
    elif e == "D" and p == 2 and peer != 1:
        new, bell = 3, not bell
    elif e == "R":
        new = 1 if p == 3 else 0
    else:
        new = p
    return (new, two, bell) if i == 0 else (one, new, bell)


def envelopes_view(state):
    return tuple(("empty", "readying", "readying", "display")[p] for p in state[:2]) + (state[2],)


def drawing(state, event):
    one, two, tray = state
    i = 0 if event.isupper() else 1
    p = state[i]
    e = event.upper()
    # 0 clear, 1 charcoal lines, 2 wax lines, 3 burnished.
    if e == "L":
        new = 1 if p == 0 or p == 2 else 2
    elif e == "B" and p == 2:
        new, tray = 3, i + 1
    elif e == "C":
        new = 0
    elif e == "T" and p == 3:
        new = 2
    else:
        new = p
    return (new, two, tray) if i == 0 else (one, new, tray)


def drawing_view(state):
    return tuple(("clear", "marked", "marked", "finished")[p] for p in state[:2]) + (state[2],)


DEFS = [
    (
        "folded-envelope-display", "FSDRfsdr", (0, 0, False), envelopes, envelopes_view,
        ("snow-envelope", "sun-envelope"),
        {"F": "fold", "S": "seal", "D": "display", "R": "retrieve"},
        {"F": "Eve", "S": "Lai", "D": "Tao", "R": "Eve",
         "f": "Lai", "s": "Tao", "d": "Eve", "r": "Lai"},
        [
            ("sealing-snow-also-seals-folded-sun", (1, 1, True), "S", (2, 2, True)),
            ("displaying-sun-unseals-snow", (2, 2, True), "d", (1, 3, False)),
            ("retrieving-snow-seals-readying-sun", (3, 1, True), "R", (1, 2, True)),
            ("display-snow-rings-bell-while-folded-sun-blocks", (2, 1, True), "D", (2, 1, False)),
            ("displaying-sun-leaves-bell-stale", (3, 2, True), "d", (3, 3, True)),
            ("retrieving-sun-clears-displayed-snow", (3, 3, False), "r", (0, 1, False)),
        ],
    ),
    (
        "drawing-tile-pair", "LBCTlbct", (0, 0, 0), drawing, drawing_view,
        ("fern-tile", "shell-tile"),
        {"L": "line", "B": "burnish", "C": "clean", "T": "soften"},
        {"L": "Jo", "B": "Ela", "C": "Min", "T": "Jo",
         "l": "Min", "b": "Jo", "c": "Ela", "t": "Min"},
        [
            ("lining-fern-converts-shell-mark-to-wax", (1, 1, 2), "L", (2, 2, 2)),
            ("cleaning-shell-removes-wax-from-fern", (2, 3, 2), "c", (1, 0, 2)),
            ("softening-fern-converts-shell-mark-to-charcoal", (3, 2, 1), "T", (2, 1, 1)),
            ("cleaning-fern-also-clears-last-burnished-tray", (3, 2, 1), "C", (0, 2, 0)),
            ("burnishing-shell-with-charcoal-uses-ferns-wax", (2, 1, 2), "b", (2, 3, 2)),
            ("burnishing-fern-fails-to-mark-tray", (2, 3, 2), "B", (3, 3, 2)),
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

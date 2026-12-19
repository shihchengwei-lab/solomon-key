"""Frozen R8 toy workflows, functional sequential noninterference."""

import json
from collections import deque

from .lineage_holdout import rename, score as score_bank, table


SEEDS = (16811, 16921, 17027)


def exhibits(state, event):
    first, second, visitor = state
    i = 0 if event.isupper() else 1
    p = state[i]
    e = event.upper()
    # Unwrapped, tagged, displayed; tags are not visible until placing.
    if e == "U":
        new = 1 if p == 0 else p
    elif e == "T":
        new = 2 if p == 1 else 1 if p == 2 else p
    elif e == "P" and p == 2:
        new, visitor = 3, i + 1
    elif e == "R":
        new = 0
    else:
        new = p
    return (new, second, visitor) if i == 0 else (first, new, visitor)


def exhibits_view(state):
    return tuple(("packed", "preparing", "preparing", "displayed")[p] for p in state[:2]) + (state[2],)


def timers(state, event):
    first, second, chime = state
    i = 0 if event.isupper() else 1
    p = state[i]
    e = event.upper()
    # -1 empty; 0 ready; 1..3 rising. Public chime identifies last ready bowl.
    if e == "K":
        new = 3 if p == -1 else p
    elif e == "T" and p > 0:
        new = p - 1
        if new == 0:
            chime = i + 1
    elif e == "M":
        new = min(3, p + 1) if p >= 1 else p
    elif e == "D":
        new = -1 if p == 0 or p >= 1 else p
    else:
        new = p
    return (new, second, chime) if i == 0 else (first, new, chime)


def timers_view(state):
    return tuple("empty" if p < 0 else "ready" if p == 0 else "rising"
                 for p in state[:2]) + (state[2],)


DEFS = [
    (
        "mini-exhibit-figures", "UTPRutpr", (0, 0, 0), exhibits, exhibits_view,
        ("cat-figure", "dog-figure"),
        {"U": "unwrap", "T": "toggle-tag", "P": "place", "R": "repack"},
        {"U": "Uma", "T": "Lan", "P": "Ari", "R": "Uma",
         "u": "Ari", "t": "Uma", "p": "Lan", "r": "Ari"},
        [
            ("tagging-cat-also-tags-dog", (1, 1, 2), "T", (2, 2, 2)),
            ("placing-dog-removes-cat-tag", (2, 2, 1), "p", (1, 3, 2)),
            ("repacking-cat-revives-dog-tag", (3, 1, 1), "R", (0, 2, 1)),
            ("placing-cat-without-own-tag-borrows-dog-tag", (1, 2, 2), "P", (3, 2, 1)),
            ("repacking-dog-clears-last-placed-indicator", (3, 3, 2), "r", (3, 0, 0)),
            ("placing-dog-with-cat-already-displayed-skips-indicator", (3, 2, 1), "p", (3, 3, 1)),
        ],
    ),
    (
        "bakery-rise-timers", "KTMDktmd", (-1, -1, 0), timers, timers_view,
        ("rye-bowl", "oat-bowl"),
        {"K": "knead", "T": "tick", "M": "more-time", "D": "discard"},
        {"K": "Io", "T": "Vic", "M": "Fae", "D": "Vic",
         "k": "Fae", "t": "Io", "m": "Vic", "d": "Fae"},
        [
            ("ticking-rye-also-advances-oat", (2, 2, 1), "T", (1, 1, 1)),
            ("adding-time-to-oat-adds-time-to-rye", (1, 1, 0), "m", (2, 2, 0)),
            ("discarding-ripe-rye-advances-oat", (0, 3, 1), "D", (-1, 2, 1)),
            ("kneading-oat-forgets-ripe-rye", (0, -1, 1), "k", (-1, 3, 1)),
            ("oat-finishes-without-shared-chime", (2, 1, 0), "t", (2, 0, 0)),
            ("discarding-oat-emits-spurious-shared-chime", (1, 2, 0), "d", (1, -1, 2)),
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

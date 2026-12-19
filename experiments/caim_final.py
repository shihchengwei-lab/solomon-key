"""Duel fixtures opened after strategy selection. These are public synthetic cases."""
from experiments.caim_cases import Case, pair


def final_cases():
    return (
        Case("warehouse/transfer", (56, 84), (
            ("bounds", pair(42, 91)), ("pack", lambda v: all(x % 7 == 0 for x in v)),
            ("count", lambda v: sum(v) == 140), ("initial", lambda v: v[0] == 56),
        ), "initial", (63, 77)),
        Case("camera/stereo", (91, 143), (
            ("format", pair(78, 170)), ("phase", lambda v: all(x % 13 == 0 for x in v)),
            ("offset", lambda v: v[1] - v[0] == 52), ("origin", lambda v: v[0] == 91),
        ), "origin", (104, 156)),
        Case("climate/anomaly", (52, 91), (
            ("format", pair(39, 117)), ("phase", lambda v: all(x % 13 == 0 for x in v)),
            ("offset", lambda v: v[1] - v[0] == 39), ("origin", lambda v: v[0] == 52),
        ), "origin", (65, 104)),
        Case("gallery/label", "福甲", (
            ("size", lambda v: type(v) is str and len(v) == 2),
            ("heading", lambda v: v[0] == "福"),
            ("mark", lambda v: v[1] == "甲"),
        ), "mark", "福乙"),
        Case("calendar/label", (9, 13), (
            ("format", pair(0, 24)), ("start", lambda v: v[0] == 9),
            ("end", lambda v: v[1] == 13),
        ), "end", (9, 14)),
        Case("shipping/untrained-step", (57, 133), (
            ("format", pair(37, 153)), ("phase", lambda v: all(x % 19 == 0 for x in v)),
            ("offset", lambda v: v[1] - v[0] == 76), ("start", lambda v: v[0] == 57),
        ), "start", (38, 114)),
    )

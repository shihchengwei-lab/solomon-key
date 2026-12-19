"""Reserved Ragnarok fixtures. The campaign opens these only after freezing its entrant."""
from valhalla_learn import Case


def final_cases():
    return (
        Case("shipping/dispatch", {"ready": (107, 139), "departure": (128, 164)},
             lambda x, y: ("board",) if y >= x + 7 else ("next",),
             lambda x, y: ("board",) if y > x + 7 else ("next",)),
        Case("audio/stereo", {"frames": (21, 50), "samples": (54, 117)},
             lambda x, y: y - 2 * x, lambda x, y: y - 2 * x or None),
        Case("catalog/reconcile", {"left_revision": (31, 59), "right_revision": (42, 75)},
             lambda x, y: ("same", x) if x == y else ("different", abs(x - y)),
             lambda x, y: ("different", abs(x - y))),
        Case("billing/unlearned-grace", {"paid": (20, 50), "opened": (39, 77)},
             lambda x, y: y <= x + 11, lambda x, y: y < x + 11),
        Case("calendar/cycle", {"start": (0, 23), "travel": (5, 48)},
             lambda x, y: (x + y) % 24, lambda x, y: x + y),
        Case("packing/remainder", {"units": (14, 55), "box": (3, 12)},
             lambda x, y: -(-x // y), lambda x, y: x // y),
    )

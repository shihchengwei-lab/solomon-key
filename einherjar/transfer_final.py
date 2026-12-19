"""Fresh transfer panels, separate from development and the first confirmation."""
from einherjar.transfer_fixtures import batch


def calibration(state, event):
    # A measurement requires warm-up and two samples before a reading can be saved.
    phase, samples, accepted = state
    if event == "W" and phase == "off":
        return "warm", 0, accepted
    if event == "M" and phase == "warm" and samples < 2:
        return phase, samples + 1, accepted
    if event == "S" and phase == "warm" and samples == 2:
        return "off", 0, min(2, accepted + 1)
    if event == "C" and phase == "warm":
        return "off", 0, accepted
    return state


FINAL_CONTRACTS = (
    ("inventory-batch", (1, 0, False), ".B+-XK", batch),
    ("calibration", ("off", 0, 0), ".WMSC", calibration),
)


def final_faults():
    def wrong(step, rule):
        return lambda state, event: rule(state, event, step(state, event))

    return {
        "inventory-batch": {
            "reopen-full-stock-erases-one": wrong(batch, lambda s, e, n: (2, 0, True) if s == (3, 0, False) and e == "B" else n),
            "cancel-empty-stock-restores-one": wrong(batch, lambda s, e, n: (1, 0, False) if s == (0, 2, True) and e == "X" else n),
            "rollback-negative-draft-commits": wrong(batch, lambda s, e, n: (0, 0, False) if s == (2, -2, True) and e == "X" else n),
            "save-unopened-full-erases-one": wrong(batch, lambda s, e, n: (2, 0, False) if s == (3, 0, False) and e == "K" else n),
            "valid-add-at-full-rejected-after-negative": wrong(batch, lambda s, e, n: s if s == (3, -2, True) and e == "+" else n),
        },
        "calibration": {
            "restart-warm-loses-two-samples": wrong(calibration, lambda s, e, n: ("warm", 0, s[2]) if s[:2] == ("warm", 2) and e == "W" else n),
            "early-save-after-one-accepted": wrong(calibration, lambda s, e, n: ("off", 0, 2) if s == ("warm", 1, 1) and e == "S" else n),
            "cancel-after-acceptance-forgets-reading": wrong(calibration, lambda s, e, n: ("off", 0, 0) if s == ("warm", 2, 1) and e == "C" else n),
            "third-accepted-reading-not-capped": wrong(calibration, lambda s, e, n: ("off", 0, 3) if s == ("warm", 2, 2) and e == "S" else n),
            "inactive-cancel-clears-two-readings": wrong(calibration, lambda s, e, n: ("off", 0, 0) if s == ("off", 0, 2) and e == "C" else n),
        },
    }

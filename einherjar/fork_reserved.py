"""New rehearsal contracts. These are not Ragnarok fixtures."""


def layout_review(state, event):
    approved, revision, stage = state
    if event == "B" and stage == 0:
        return approved, approved, 1
    if event == "A" and stage == 1 and revision < 3:
        return approved, revision + 1, 1
    if event == "D" and stage == 1 and revision:
        return approved, revision - 1, 1
    if event == "P" and stage == 1 and revision:
        return approved, revision, 2
    if event == "E" and stage == 2:
        return approved, revision, 1
    if event == "S" and stage == 2:
        return revision, 0, 0
    if event == "X" and stage:
        return approved, 0, 0
    return state


def shipment_review(state, event):
    sent, loaded, checked = state
    if event == "L" and not checked and loaded < 3:
        return sent, loaded + 1, False
    if event == "U" and not checked and loaded:
        return sent, loaded - 1, False
    if event == "V" and loaded:
        return sent, loaded, True
    if event == "D" and checked and sent < 3:
        return min(3, sent + loaded), 0, False
    if event == "R" and sent:
        return sent - 1, loaded, checked
    if event == "X" and loaded:
        return sent, 0, False
    return state


CONTRACTS = (
    ("layout-review", (1, 0, 0), ".BADPESX", layout_review),
    ("shipment-review", (0, 0, False), ".LUVDRX", shipment_review),
)


def variants():
    def wrong(step, at, event, bad):
        return lambda s, e: bad if s == at and e == event else step(s, e)
    l, s = layout_review, shipment_review
    return {
        "layout-review": {
            "cancel-preview-saves-draft": wrong(l, (2, 3, 2), "X", (3, 0, 0)),
            "publish-preview-reuses-prior": wrong(l, (3, 1, 2), "S", (3, 0, 0)),
            "resume-preview-loses-draft": wrong(l, (2, 3, 2), "E", (2, 2, 1)),
            "open-next-draft-loses-approval": wrong(l, (3, 0, 0), "B", (2, 3, 1)),
            "preview-edit-not-ignored": wrong(l, (3, 2, 2), "A", (3, 3, 2)),
        },
        "shipment-review": {
            "cancel-load-changes-shipped": wrong(s, (2, 3, True), "X", (0, 0, False)),
            "dispatch-overrides-prior-shipments": wrong(s, (2, 1, True), "D", (1, 0, False)),
            "return-resets-active-load": wrong(s, (3, 2, True), "R", (2, 0, False)),
            "unload-after-verification": wrong(s, (2, 2, True), "U", (2, 1, True)),
            "verify-max-load-clears-load": wrong(s, (1, 3, False), "V", (1, 0, False)),
        },
    }

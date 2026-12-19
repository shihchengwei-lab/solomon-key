"""Separate ordinary workflows for the second frozen comparison."""


def route_plan(state, event):
    published, open_plan, stops = state
    if event == "B" and not open_plan:
        return published, True, published
    if event == "A" and open_plan and stops < 4:
        return published, True, stops + 1
    if event == "U" and open_plan and stops:
        return published, True, stops - 1
    if event == "P" and open_plan and stops >= 2:
        return stops, False, 0
    if event == "X" and open_plan:
        return published, False, 0
    return state


def part_review(state, event):
    lane, cycles, reworked = state
    if event == "L" and lane == "idle":
        return "loaded", cycles, reworked
    if event == "I" and lane == "loaded":
        return "checked", cycles, reworked
    if event == "R" and lane == "checked":
        return "loaded", cycles, True
    if event == "A" and lane == "checked":
        return "idle", min(2, cycles + 1), False
    if event == "X" and lane != "idle":
        return "idle", cycles, False
    return state


CONTRACTS = (("route-plan", (1, False, 0), ".BAUPX", route_plan),
             ("part-review", ("idle", 0, False), ".LIRAX", part_review))


def variants():
    def wrong(step, target, action, changed):
        return lambda s, e: changed if (s, e) == (target, action) else step(s, e)
    p, r = route_plan, part_review
    return {
        "route-plan": {
            "cancel-copies-four-stop-draft": wrong(p, (2, True, 4), "X", (4, False, 0)),
            "published-empty-edits-clears-route": wrong(p, (4, True, 0), "P", (0, False, 0)),
            "publish-after-removal-keeps-previous": wrong(p, (4, True, 3), "P", (4, False, 0)),
            "begin-after-last-publish-duplicates-stop": wrong(p, (3, False, 0), "B", (3, True, 4)),
            "undo-at-empty-synthesizes-stop": wrong(p, (2, True, 0), "U", (2, True, 1)),
        },
        "part-review": {
            "cancel-reworked-part-counts-as-approved": wrong(r, ("checked", 1, True), "X", ("idle", 2, False)),
            "approve-second-reworked-part-keeps-old-count": wrong(r, ("checked", 1, True), "A", ("idle", 1, False)),
            "load-after-two-approvals-resets-count": wrong(r, ("idle", 2, False), "L", ("loaded", 0, False)),
            "repeat-inspection-drops-history": wrong(r, ("checked", 1, True), "I", ("checked", 1, False)),
            "abort-loaded-rework-resets-approved-count": wrong(r, ("loaded", 2, True), "X", ("idle", 0, False)),
        },
    }

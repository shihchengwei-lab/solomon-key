"""New functional workflows for late-transition rehearsal, not the match holdout."""


def print_queue(state, event):
    ready, pages, sent = state
    if event == "B" and not ready:
        return True, 0, sent
    if event == "P" and ready and pages < 3:
        return ready, pages + 1, sent
    if event == "X" and ready:
        return False, 0, sent
    if event == "S" and ready and pages >= 2 and sent < 2:
        return False, 0, sent + 1
    if event == "C" and not ready and sent:
        return False, 0, sent - 1
    return state


def audio_edit(state, event):
    saved, draft, mode = state
    if event == "B" and mode == 0:
        return saved, saved, 1
    if event == "+" and mode == 1 and draft < 3:
        return saved, draft + 1, 1
    if event == "-" and mode == 1 and draft:
        return saved, draft - 1, 1
    if event == "R" and mode == 1 and draft > 0:
        return saved, draft, 2
    if event == "S" and mode == 2:
        return draft, 0, 0
    if event == "X" and mode:
        return saved, 0, 0
    return state


CONTRACTS = (
    ("print-queue", (False, 0, 0), ".BPXSC", print_queue),
    ("audio-edit", (1, 0, 0), ".B+-RSX", audio_edit),
)


def reserved():
    def wrong(step, when, result):
        return lambda s, e: result if when(s, e) else step(s, e)

    return {
        "print-queue": {
            "cancel-third-page-clears-sent": wrong(print_queue, lambda s, e: s == (True, 3, 1) and e == "X", (False, 0, 0)),
            "ack-at-capacity-clears-all": wrong(print_queue, lambda s, e: s == (False, 0, 2) and e == "C", (False, 0, 0)),
            "duplicate-begin-discards-pages": wrong(print_queue, lambda s, e: s == (True, 2, 1) and e == "B", (True, 0, 1)),
            "reject-second-three-page-job": wrong(print_queue, lambda s, e: s == (True, 3, 1) and e == "S", (True, 3, 1)),
            "ack-during-draft-decrements-sent": wrong(print_queue, lambda s, e: s == (True, 1, 1) and e == "C", (True, 1, 0)),
        },
        "audio-edit": {
            "cancel-rendered-draft-persists": wrong(audio_edit, lambda s, e: s == (2, 3, 2) and e == "X", (3, 0, 0)),
            "reject-removal-after-save": wrong(audio_edit, lambda s, e: s == (3, 2, 1) and e == "-", (3, 2, 1)),
            "save-rejects-rendered-full-edit": wrong(audio_edit, lambda s, e: s == (2, 3, 2) and e == "S", (2, 3, 2)),
            "edit-rendered-preview": wrong(audio_edit, lambda s, e: s == (3, 3, 2) and e == "-", (3, 2, 2)),
            "reopen-at-capacity-clears-original": wrong(audio_edit, lambda s, e: s == (3, 0, 0) and e == "B", (0, 3, 1)),
        },
    }

"""Pure local reduction of Temporal #13337, absent from the cached index order."""


def responses(inp, drop_repeat_link=False):
    """A toy receipt ledger returns the same completed result and receipt."""
    requests, updates, replies = {}, {}, []
    for req, update, attach in inp["calls"]:
        replay = update in updates
        if not replay:
            updates[update] = "ok"
            if attach:
                requests.setdefault(req, "receipt:" + req)
        receipt = requests.get(req)
        replies.append([updates[update], None if replay and drop_repeat_link else receipt])
    return replies


VECTORS = [
    ({"calls": [["r", "u", True], ["r", "u", True]]}, [["ok", "receipt:r"], ["ok", "receipt:r"]]),
    ({"calls": [["r", "u", False], ["r", "u", False]]}, [["ok", None], ["ok", None]]),
    ({"calls": [["r", "u", True], ["s", "v", True]]}, [["ok", "receipt:r"], ["ok", "receipt:s"]]),
]
CASES = {118: dict(
    title="Temporal #13337", source="https://github.com/temporalio/temporal/pull/13337",
    axis="idempotent receipt replay",
    behavior="A completed repeat returns the original attached receipt as well as its result.",
    inputs=[x for x, _ in VECTORS],
    reference=lambda x: next(y for key, y in VECTORS if x == key),
    correct=responses, changed=lambda x: responses(x, True),
)}
EXCLUDED = {}

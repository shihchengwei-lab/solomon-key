"""Frozen local reductions of functional behaviors, not upstream reproductions."""
from datetime import datetime, timezone
from types import SimpleNamespace

from hypothesis import strategies as st


def model(name, init, commands, signature, rules, queries=()):
    return SimpleNamespace(
        KIND="machine", NAME=name, DESCRIPTION=name, SIGNATURE=signature,
        INIT=init, COMMANDS=commands, QUERIES=queries, RULES=rules,
        ALLOWED_ERRORS={}, MAX_STEPS=12, EXAMPLES=[],
    )


def rule(name, check, scope="step"):
    return {"id": name, "scope": scope, "text": name, "check": check}


PAGES = [["b", "c", "a"], ["y", "z", "x"], ["a", "b", "c"], ["x", "z", "y"]]


def complete_page(step):
    if step["op"] != "resume" or step["result"] is None:
        return True
    return set(step["result"]) == set(step["init"]["page"])


TEMPORAL = model(
    "checkpoint_identity", {"page": st.sampled_from(PAGES)},
    {"interrupt": {"published": st.integers(1, 2)},
     "reader": {"ordered": st.booleans()}, "resume": {}, "observe": {}},
    """def start(page: list) -> dict
def interrupt(state: dict, published: int) -> tuple[dict, bool]
def reader(state: dict, ordered: bool) -> tuple[dict, bool]
def resume(state: dict) -> tuple[dict, list | None]
def observe(state: dict) -> tuple[dict, bool]""",
    [rule("successful_resume_covers_page", complete_page)],
)


def temporal(fault=None):
    def start(page):
        return {"page": page, "ordered": False, "saved": None}

    def rows(state):
        return sorted(state["page"]) if state["ordered"] else state["page"]

    def interrupt(state, published):
        state["saved"] = rows(state)[:published]
        return state, True

    def reader(state, ordered):
        state["ordered"] = ordered
        return state, True

    def resume(state):
        prior = state["saved"]
        if prior is None:
            return state, None
        current = rows(state)
        compatible = current[:len(prior)] == prior
        if fault == "position_without_identity" or compatible:
            # Compatible order may safely resume by position.
            result = prior + current[len(prior):]
        else:
            result = prior + current
        state["saved"] = None
        return state, result

    return {"start": start, "interrupt": interrupt, "reader": reader,
            "resume": resume, "observe": lambda state: (state, True)}


def live_queue(step):
    if step["op"] != "settle":
        return True
    snap = step["after"]["snapshot"]
    return snap["pending"] == 0 or snap["running"]


HANDOFF = model(
    "local_worker_handoff", {},
    {"prepare": {}, "retire": {}, "publish": {}, "settle": {}, "inspect": {}},
    """def start() -> dict
def prepare(state: dict) -> tuple[dict, bool]
def retire(state: dict) -> tuple[dict, bool]
def publish(state: dict) -> tuple[dict, bool]
def settle(state: dict) -> tuple[dict, bool]
def inspect(state: dict) -> tuple[dict, bool]
def snapshot(state: dict) -> dict""",
    [rule("settled_queue_has_worker", live_queue)], ("snapshot",),
)


def handoff(fault=None):
    def start():
        return {"running": True, "pending": 0, "prepared": None}

    def prepare(s):
        s["prepared"] = s["running"]
        return s, True

    def retire(s):
        if s["pending"] == 0:
            s["running"] = False
        return s, True

    def publish(s):
        if s["prepared"] is not None:
            saw_worker = s["prepared"]
            s["prepared"] = None
            s["pending"] += 1
            if not saw_worker:
                s["running"] = True
        return s, True

    def settle(s):
        if s["pending"] and not s["running"] and fault != "forgot_wakeup":
            s["running"] = True
        return s, True

    return {"start": start, "prepare": prepare, "retire": retire, "publish": publish,
            "settle": settle, "inspect": lambda s: (s, True),
            "snapshot": lambda s: {"running": s["running"], "pending": s["pending"]}}


CUTOVER = ("1582-10-10", "1582-10-15")
DATES = ("1500-01-01", "1582-10-04", *CUTOVER, "1582-10-16", "1969-12-31", "1970-01-01", "2000-01-01")
FRACTIONS = (0, 1, 1000, 123456, 999999)
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def preserves_instant(step):
    if step["op"] != "literal":
        return True
    a = step["args"]
    delta = (datetime.fromisoformat(a["day"]).replace(
        hour=12, microsecond=a["fraction"], tzinfo=timezone.utc) - EPOCH)
    expected = ((delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds)
    return step["result"] == expected


SPARK = model(
    "utc_literal_identity", {},
    {"literal": {"day": st.sampled_from(DATES), "fraction": st.sampled_from(FRACTIONS)},
     "inspect": {}},
    """def start() -> dict
def literal(state: dict, day: str, fraction: int) -> tuple[dict, int]
def inspect(state: dict) -> tuple[dict, bool]""",
    [rule("preserve_utc_microseconds", preserves_instant)],
)


def spark(fault=None):
    def literal(s, day, fraction):
        if fault == "calendar_alias" and day == CUTOVER[0]:
            day = CUTOVER[1]
        if fault == "truncated_fraction":
            fraction = fraction // 1000 * 1000
        whole_days = datetime.fromisoformat(day).toordinal() - EPOCH.toordinal()
        return s, (whole_days * 86400 + 43200) * 1_000_000 + fraction

    return {"start": dict, "literal": literal, "inspect": lambda s: (s, True)}


CASES = {
    "temporal": (TEMPORAL, temporal, ("position_without_identity",)),
    "handoff": (HANDOFF, handoff, ("forgot_wakeup",)),
    "spark": (SPARK, spark, ("calendar_alias", "truncated_fraction")),
}


def case(init, *ops):
    return {"init": init, "ops": [(op, args) for op, args in ops]}


WITNESSES = {
    "temporal": {"position_without_identity": case(
        {"page": PAGES[0]}, ("interrupt", {"published": 1}),
        ("reader", {"ordered": True}), ("resume", {}))},
    "handoff": {"forgot_wakeup": case({}, ("prepare", {}), ("retire", {}),
        ("publish", {}), ("settle", {}))},
    "spark": {
        "calendar_alias": case({}, ("literal", {"day": CUTOVER[0], "fraction": 123456}),
                               ("literal", {"day": CUTOVER[1], "fraction": 123456})),
        "truncated_fraction": case({}, ("literal", {"day": "2000-01-01", "fraction": 123456})),
    },
}

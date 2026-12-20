"""Independent local Flink #30080 reduction: plan rehydration preserves arity.

The clock and day values are synthetic; no services or real planner are used.
"""
from datetime import timedelta

from hypothesis import strategies as st


KIND = "machine"
NAME = "timestamp_overload_rehydration"
DESCRIPTION = "Resolving a saved plan preserves its timestamp overload across changes to registry order."
SIGNATURE = """
def start(clock: int) -> dict
def capture(state: dict, arity: int, day: int) -> tuple[dict, bool]
def reorder(state: dict, unary_first: bool) -> tuple[dict, bool]
def resolve(state: dict) -> tuple[dict, dict]
def discard(state: dict) -> tuple[dict, bool]
def inspect(state: dict) -> tuple[dict, bool]
"""
INIT = {"clock": st.sampled_from((17, 31, 57))}
COMMANDS = {
    "capture": {"arity": st.integers(0, 1), "day": st.sampled_from((-1, 0, 2))},
    "reorder": {"unary_first": st.booleans()},
    "resolve": {},
    "discard": {},
    "inspect": {},
}
QUERIES = []
ALLOWED_ERRORS = {}
MAX_STEPS = 12
EXAMPLES = []
WORKFLOW = ("capture", "reorder", "resolve")
FAULTS = ("first_registered", "stale_registry_slot")


def plan_meaning(init, _initial, steps):
    captured = None
    for step in steps:
        if step["op"] == "capture":
            captured = step["args"]
        elif step["op"] == "discard":
            captured = None
        elif step["op"] == "resolve":
            want = {"status": "empty"}
            if captured is not None:
                argc = captured["arity"]
                value = (timedelta(days=captured["day"]) // timedelta(seconds=1)
                         if argc else init["clock"])
                want = {"status": "value", "arity": argc, "value": value}
            if step["result"] != want:
                return False
    return True


RULES = [{
    "id": "F1", "scope": "trace", "text": "Restore the overload that fits the saved argument list.",
    "check": plan_meaning,
}]


def implementation(fault=None):
    def start(clock):
        return {"clock": clock, "registry_order": [1, 0], "packet": None}

    def capture(state, arity, day):
        arguments = [day] if arity else []
        state["packet"] = {"name": "timestamp", "arguments": arguments,
                           "old_slot": state["registry_order"].index(arity)}
        return state, True

    def reorder(state, unary_first):
        state["registry_order"] = [1, 0] if unary_first else [0, 1]
        return state, True

    def resolve(state):
        packet = state["packet"]
        if packet is None:
            return state, {"status": "empty"}
        args = packet["arguments"]
        argc = len(args)
        choices = [(packet["name"], arity) for arity in state["registry_order"]]
        found = next(n for name, n in choices if name == packet["name"] and n == argc)
        if fault == "first_registered":
            found = next(n for name, n in choices if name == packet["name"])
        elif fault == "stale_registry_slot":
            _, found = choices[packet["old_slot"]]
        if found != argc:
            return state, {"status": "arity_error", "arity": found}
        result = 86400 * args[0] if found else state["clock"]
        return state, {"status": "value", "arity": found, "value": result}

    def discard(state):
        state["packet"] = None
        return state, True

    def inspect(state):
        return state, True

    return {"start": start, "capture": capture, "reorder": reorder, "resolve": resolve,
            "discard": discard, "inspect": inspect}


def _fixture(*ops):
    return {"init": {"clock": 31}, "ops": list(ops)}


DIRECT = {
    fault: _fixture(("capture", {"arity": 1, "day": -1}),
                    ("reorder", {"unary_first": False}), ("resolve", {}))
    for fault in FAULTS
}
NORMAL = [
    _fixture(("resolve", {})),
    _fixture(("capture", {"arity": 1, "day": -1}), ("resolve", {})),
    _fixture(("capture", {"arity": 1, "day": 2}), ("reorder", {"unary_first": True}),
             ("inspect", {}), ("resolve", {})),
    _fixture(("capture", {"arity": 0, "day": 0}), ("reorder", {"unary_first": False}),
             ("discard", {}), ("resolve", {})),
]

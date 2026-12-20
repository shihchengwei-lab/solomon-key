"""Independent, in-memory generation/ordinal holdout based on Motion #1996."""
from hypothesis import strategies as st

KIND = "machine"
NAME = "inventory_generation"
DESCRIPTION = "Deferred cleanup of a missing inventory item is scoped to its source generation."
SIGNATURE = """
def start(layout: str) -> dict
def capture(state: dict, ordinal: str) -> tuple[dict, bool]
def replace(state: dict, layout: str) -> tuple[dict, bool]
def inspect(state: dict) -> tuple[dict, bool]
def repair(state: dict, ordinal: str) -> tuple[dict, bool]
def resolve(state: dict) -> tuple[dict, bool]
def snapshot(state: dict) -> dict
"""
LAYOUTS = {
    "morning": {"1": ["garnet", False], "2": ["amber", True]},
    "evening": {"1": ["pearl", True], "2": ["jade", False]},
    "sparse": {"2": ["quartz", False]},
}
INIT = {"layout": st.sampled_from(tuple(LAYOUTS))}
COMMANDS = {
    "capture": {"ordinal": st.sampled_from(("1", "2"))},
    "replace": {"layout": st.sampled_from(tuple(LAYOUTS))},
    "inspect": {},
    "repair": {"ordinal": st.sampled_from(("1", "2"))},
    "resolve": {},
}
QUERIES = ["snapshot"]
ALLOWED_ERRORS = {}
MAX_STEPS = 12
EXAMPLES = []
WORKFLOW = ("capture", "replace", "resolve")
FAULTS = ("stale_cleanup",)
DIRECT = {
    "init": {"layout": "morning"},
    "ops": [("capture", {"ordinal": "1"}), ("replace", {"layout": "evening"}),
            ("resolve", {})],
}


def observed_rows(s):
    return s["rows"]


def check_trace(init, first, steps):
    generation = 0
    pending = None
    rows = dict(LAYOUTS[init["layout"]])
    if first["snapshot"] != rows:
        return False
    for step in steps:
        op, args = step["op"], step["args"]
        result = True
        if op == "capture":
            ordinal = args["ordinal"]
            captured = ordinal in rows and not rows[ordinal][1]
            pending = (generation, ordinal) if captured else None
            result = captured
        elif op == "replace":
            generation += 1
            rows = dict(LAYOUTS[args["layout"]])
        elif op == "repair":
            ordinal = args["ordinal"]
            result = ordinal in rows
            if result:
                rows[ordinal] = [rows[ordinal][0], True]
        elif op == "resolve":
            result = False
            if pending is not None:
                epoch, ordinal = pending
                if epoch == generation and ordinal in rows and not rows[ordinal][1]:
                    rows.pop(ordinal)
                    result = True
            pending = None
        if step["result"] != result or step["after"]["snapshot"] != rows:
            return False
    return True


RULES = [{"id": "generation_scoped_cleanup", "scope": "trace", "text":
          "Reject deferred cleanup on a new inventory or a repaired item.",
          "check": check_trace}]


def implementation(fault=None):
    if fault is not None and fault not in FAULTS:
        raise ValueError(fault)

    def start(layout):
        return {"epoch": 0, "rows": dict(LAYOUTS[layout]), "job": None}

    def capture(state, ordinal):
        item = state["rows"].get(ordinal)
        if item is not None and not item[1]:
            state["job"] = {"epoch": state["epoch"], "ordinal": ordinal}
        else:
            state["job"] = None
        return state, state["job"] is not None

    def replace(state, layout):
        return {**state, "epoch": state["epoch"] + 1, "rows": dict(LAYOUTS[layout])}, True

    def inspect(state):
        return state, True

    def repair(state, ordinal):
        item = state["rows"].get(ordinal)
        if item is None:
            return state, False
        state["rows"][ordinal] = [item[0], True]
        return state, True

    def resolve(state):
        job = state.pop("job")
        state["job"] = None
        if job is None:
            return state, False
        ordinal = job["ordinal"]
        current = state["rows"].get(ordinal)
        if job["epoch"] != state["epoch"]:
            if fault != "stale_cleanup":
                return state, False
        elif current is None or current[1]:
            return state, False
        return state, state["rows"].pop(ordinal, None) is not None

    return {"start": start, "capture": capture, "replace": replace, "inspect": inspect,
            "repair": repair, "resolve": resolve, "snapshot": observed_rows}

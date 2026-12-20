"""Independent Spark #60984 model: nested projection keeps source field identity.

This uses small local records, not ORC, Spark, or an upstream regression test.
"""
from hypothesis import strategies as st


KIND = "machine"
NAME = "nested_projection_binding"
DESCRIPTION = "A compact or reordered nested view cannot change which source leaf a selection reads."
SOURCE = "https://github.com/apache/spark/pull/60984"
SIGNATURE = """
def start(salt: int) -> dict
def select(state: dict, field: str) -> tuple[dict, bool]
def project(state: dict, siblings: list) -> tuple[dict, bool]
def read(state: dict) -> tuple[dict, dict]
def reset(state: dict) -> tuple[dict, bool]
def inspect(state: dict) -> tuple[dict, bool]
"""
FIELDS = ("a", "b", "c")
LAYOUTS = [["a", "b", "c"], ["b", "a", "c"], ["c", "a", "b"],
           ["b"], ["a"], ["a", "c"], ["c", "b"], ["b", "c"], []]
INIT = {"salt": st.sampled_from((-90, 0, 70))}
COMMANDS = {"select": {"field": st.sampled_from(FIELDS)},
            "project": {"siblings": st.sampled_from(LAYOUTS)},
            "read": {}, "reset": {}, "inspect": {}}
QUERIES = []
ALLOWED_ERRORS = {}
MAX_STEPS = 12
EXAMPLES = []
WORKFLOW = ("select", "project", "read")
FAULTS = ("compacted_ordinal",)


def reads_original_leaf(init, _initial, steps):
    # Oracle uses named original data; it never interprets view positions.
    salt = init["salt"]
    original = {"a": [salt + 11, salt - 4], "b": [salt + 22, salt + 7],
                "c": [salt + 35, salt + 3]}
    names, selected = FIELDS, None
    for step in steps:
        op = step["op"]
        if op == "select":
            selected = step["args"]["field"]
        elif op == "project":
            names = step["args"]["siblings"]
        elif op == "reset":
            names, selected = FIELDS, None
        elif op == "read":
            wanted = ({"field": selected, "values": original[selected]}
                      if selected in names else {"status": "absent"})
            if step["result"] != wanted:
                return False
    return True


RULES = [{
    "id": "P1", "scope": "trace", "text": "Projected selections retain the original leaf values.",
    "check": reads_original_leaf,
}]


def implementation(fault=None):
    def start(salt):
        rows = [[salt + n for n in values] for values in ((11, 22, 35), (-4, 7, 3))]
        return {"structs": rows, "view": list(enumerate(FIELDS)), "selected": None}

    def select(state, field):
        state["selected"] = field
        return state, True

    def project(state, siblings):
        state["view"] = [(FIELDS.index(key), key) for key in siblings]
        return state, True

    def read(state):
        field = state["selected"]
        for position, (physical, key) in enumerate(state["view"]):
            if field == key:
                index = position if fault == "compacted_ordinal" else physical
                return state, {"field": field, "values": [row[index] for row in state["structs"]]}
        return state, {"status": "absent"}

    def reset(state):
        state["view"], state["selected"] = list(enumerate(FIELDS)), None
        return state, True

    return {"start": start, "select": select, "project": project, "read": read, "reset": reset,
            "inspect": lambda state: (state, True)}


def _witness(*ops):
    return {"init": {"salt": 0}, "ops": list(ops)}


DIRECT = {"compacted_ordinal": _witness(
    ("select", {"field": "b"}), ("project", {"siblings": ["b"]}), ("read", {}))}
REORDER_WITNESS = _witness(
    ("select", {"field": "c"}), ("project", {"siblings": ["c", "a", "b"]}), ("read", {}))
NORMAL = [
    _witness(("read", {})),
    _witness(("select", {"field": "b"}), ("read", {})),
    _witness(("select", {"field": "a"}), ("project", {"siblings": ["a"]}), ("read", {})),
    _witness(("select", {"field": "c"}), ("project", {"siblings": ["a", "c"]}),
             ("reset", {}), ("read", {})),
    _witness(("select", {"field": "c"}), ("project", {"siblings": ["a"]}), ("read", {})),
]

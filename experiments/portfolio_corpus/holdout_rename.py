"""Independent local machine for Iceberg #19288, not an upstream reproduction."""
from hypothesis import strategies as st

KIND = "machine"
NAME = "rename_preserves_declaration"
DESCRIPTION = "A declared field uses its stable identity through rename and publish."
MAX_STEPS = 12
EXAMPLES = []
INIT = {"schema": st.sampled_from(("invoice", "receipt"))}
COMMANDS = {
    "declare": {"field": st.sampled_from((4, 5, 6))},
    "stage_rename": {"field": st.sampled_from((4, 5, 6)),
                     "label": st.sampled_from(("id", "group", "old_id", "other"))},
    "persist": {},
    "move_parent": {"parent": st.sampled_from(("records", "archive"))},
    "inspect": {},
    "rollback": {},
}
QUERIES = ("published",)
ALLOWED_ERRORS = {}
SIGNATURE = """def start(schema: str) -> dict
def declare(state: dict, field: int) -> tuple[dict, bool]
def stage_rename(state: dict, field: int, label: str) -> tuple[dict, bool]
def persist(state: dict) -> tuple[dict, bool]
def move_parent(state: dict, parent: str) -> tuple[dict, bool]
def inspect(state: dict) -> tuple[dict, bool]
def rollback(state: dict) -> tuple[dict, bool]
def published(state: dict) -> dict"""
WORKFLOW = ("declare", "stage_rename", "persist")
FAULTS = ("resolve_old_label",)


def initial_names(schema):
    return {4: "id", 5: "group", 6: "label" if schema == "invoice" else "note"}


def implementation(fault=None):
    def start(schema):
        fields = initial_names(schema)
        return {"fields": fields.copy(), "parent": "records", "declared": None,
                "old_label": None, "committed": fields, "committed_parent": "records",
                "committed_id": None}

    def declare(s, field):
        s["declared"], s["old_label"] = field, s["fields"][field]
        return s, True

    def stage_rename(s, field, label):
        s["fields"][field] = label
        return s, True

    def move_parent(s, parent):
        s["parent"] = parent
        return s, True

    def persist(s):
        if len(set(s["fields"].values())) != len(s["fields"]):
            return s, False
        field = s["declared"]
        if fault == "resolve_old_label" and s["old_label"] is not None:
            field = next((i for i, label in s["fields"].items()
                          if label == s["old_label"]), field)
        s["committed"] = s["fields"].copy()
        s["committed_parent"] = s["parent"]
        s["committed_id"] = field
        return s, True

    def rollback(s):
        s["fields"] = s["committed"].copy()
        s["parent"] = s["committed_parent"]
        s["declared"] = s["committed_id"]
        s["old_label"] = s["fields"].get(s["declared"])
        return s, True

    def inspect(s):
        return s, True

    def published(s):
        field = s["committed_id"]
        return {"id": field, "path": None if field is None else
                s["committed_parent"] + "." + s["committed"][field]}

    return {fn.__name__: fn for fn in
            (start, declare, stage_rename, move_parent, persist, rollback, inspect, published)}


def check_trace(init, started, steps):
    # The oracle follows which declaration was made, never looking up the field by label.
    if started["published"] != {"id": None, "path": None}:
        return False
    staged = list(initial_names(init["schema"]).values())
    committed = staged[:]
    parent = committed_parent = "records"
    declared = committed_id = None
    observed = started["published"]
    for step in steps:
        op, args = step["op"], step["args"]
        if op == "declare":
            declared = args["field"]
        elif op == "stage_rename":
            staged[args["field"] - 4] = args["label"]
        elif op == "move_parent":
            parent = args["parent"]
        elif op == "rollback":
            staged, declared, parent = committed[:], committed_id, committed_parent
        elif op == "persist":
            valid = len(set(staged)) == len(staged)
            if step["result"] != valid:
                return False
            if valid:
                committed, committed_id, committed_parent = staged[:], declared, parent
                label = None if declared is None else parent + "." + staged[declared - 4]
                observed = {"id": declared, "path": label}
        if step["after"]["published"] != observed:
            return False
    return True


RULES = [{"id": "stable_declaration", "scope": "trace",
          "text": "Publishing a rename preserves the declared field's identity.",
          "check": check_trace}]

DIRECT = {"resolve_old_label": {"init": {"schema": "invoice"}, "ops": [
    ("declare", {"field": 4}),
    ("move_parent", {"parent": "archive"}),
    ("stage_rename", {"field": 4, "label": "old_id"}),
    ("stage_rename", {"field": 5, "label": "id"}),
    ("persist", {}),
]}}

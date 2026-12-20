"""Fresh local machine: a projected label is not a source-column identity."""
from hypothesis import strategies as st

KIND = "machine"
NAME = "view_keeps_original_binding"
DESCRIPTION = "A saved view resolves the originally bound source column across schema edits."
MAX_STEPS = 12
EXAMPLES = []
SCHEMAS = {
    "colors": {"base": [["left", "a", "name", 10], ["right", "b", "shade", 20]],
               "extensions": [["left", "c", "shade", 30], ["right", "d", "name", 40]]},
    "cities": {"base": [["left", "a", "city", 50], ["right", "b", "zone", 60]],
               "extensions": [["left", "c", "zone", 70], ["right", "d", "city", 80]]},
}
# Data only: row lists are [source, immutable column ID, projected name, toy value].
INIT = {"schema": st.sampled_from(tuple(SCHEMAS))}
COMMANDS = {
    "capture": {"slot": st.integers(0, 3)},
    "insert_column": {"extension": st.integers(0, 1), "at": st.integers(0, 3)},
    "resolve": {},
    "drop_column": {"column_id": st.sampled_from(("a", "b", "c", "d"))},
    "reverse_projection": {},
    "clear_view": {},
    "inspect": {},
}
QUERIES = ("visible",)
ALLOWED_ERRORS = {}
SIGNATURE = """def start(schema: str) -> dict
def capture(state: dict, slot: int) -> tuple[dict, bool]
def insert_column(state: dict, extension: int, at: int) -> tuple[dict, bool]
def resolve(state: dict) -> tuple[dict, dict]
def drop_column(state: dict, column_id: str) -> tuple[dict, bool]
def reverse_projection(state: dict) -> tuple[dict, bool]
def clear_view(state: dict) -> tuple[dict, bool]
def inspect(state: dict) -> tuple[dict, bool]
def visible(state: dict) -> list"""
WORKFLOW = ("capture", "insert_column", "resolve")
FAULTS = ("same_label_rebinds_source",)


def implementation(fault=None):
    def start(schema):
        spec = SCHEMAS[schema]
        return {"columns": list(spec["base"]), "extensions": spec["extensions"], "view": None}

    def capture(s, slot):
        if slot >= len(s["columns"]):
            return s, False
        source, identity, label, _ = s["columns"][slot]
        s["view"] = (slot, label, source, identity)
        return s, True

    def insert_column(s, extension, at):
        candidate = s["extensions"][extension]
        if any(c[:2] == candidate[:2] for c in s["columns"]):
            return s, False
        s["columns"].insert(at, candidate)
        return s, True

    def resolve(s):
        if s["view"] is None:
            return s, {"status": "unbound"}
        slot, label, source, identity = s["view"]
        original = next((r for r in s["columns"] if r[:2] == [source, identity]), None)
        if fault == "same_label_rebinds_source" and slot < len(s["columns"]):
            at_slot = s["columns"][slot]
            if at_slot[2] == label:
                original = at_slot
        if original is None:
            return s, {"status": "gone"}
        return s, {"status": "ok", "source": original[0], "id": original[1], "value": original[3]}

    def drop_column(s, column_id):
        prior = s["columns"]
        s["columns"] = [r for r in prior if r[1] != column_id]
        return s, len(s["columns"]) != len(prior)

    def reverse_projection(s):
        s["columns"].reverse()
        return s, True

    def clear_view(s):
        s["view"] = None
        return s, True

    def inspect(s):
        return s, True

    def visible(s):
        return [r[2] for r in s["columns"]]

    return {fn.__name__: fn for fn in
            (start, capture, insert_column, resolve, drop_column,
             reverse_projection, clear_view, inspect, visible)}


def check_trace(init, observed_start, steps):
    spec = SCHEMAS[init["schema"]]
    all_columns = {r[1]: r for r in spec["base"] + spec["extensions"]}
    order = [r[1] for r in spec["base"]]
    binding = None
    if observed_start["visible"] != [all_columns[k][2] for k in order]:
        return False
    for step in steps:
        op, a = step["op"], step["args"]
        expected = True
        if op == "capture":
            expected = a["slot"] < len(order)
            if expected:
                binding = order[a["slot"]]
        elif op == "insert_column":
            identity = spec["extensions"][a["extension"]][1]
            expected = identity not in order
            if expected:
                index = min(a["at"], len(order))
                order = order[:index] + [identity] + order[index:]
        elif op == "drop_column":
            expected = a["column_id"] in order
            if expected:
                order = [k for k in order if k != a["column_id"]]
        elif op == "reverse_projection":
            order = list(reversed(order))
        elif op == "clear_view":
            binding = None
        elif op == "resolve":
            if binding is None:
                expected = {"status": "unbound"}
            elif binding not in order:
                expected = {"status": "gone"}
            else:
                source, identity, _label, value = all_columns[binding]
                expected = {"status": "ok", "source": source, "id": identity, "value": value}
        if step["result"] != expected or step["after"]["visible"] != [all_columns[k][2] for k in order]:
            return False
    return True


RULES = [{"id": "stable_source_binding", "scope": "trace",
          "text": "A saved binding obeys source identity even with a repeated projection label.",
          "check": check_trace}]
DIRECT = {"same_label_rebinds_source": {"init": {"schema": "colors"}, "ops": [
    ("capture", {"slot": 1}),
    ("insert_column", {"extension": 0, "at": 1}),
    ("resolve", {}),
]}}

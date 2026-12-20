"""Independent Flink #30075 reduction, entirely in memory."""
from hypothesis import strategies as st

KIND = "machine"
NAME = "materialized_column_identity"
DESCRIPTION = "Refresh keeps query values attached to their names across catalog projection and reorder."
SOURCE = "https://github.com/apache/flink/pull/30075"
SCHEMAS = [["a", "b"], ["b", "x", "y", "a"], ["b", "a"], ["x", "a", "y"]]
QUERIED = [
    [["x", 202], ["b", 203], ["y", 9], ["a", 101]],
    [["a", 5], ["b", 5], ["x", 5], ["y", 5]],
    [["b", 17], ["a", 11], ["y", 41], ["x", 23]],
    [["a", 10], ["b", 20], ["x", 30], ["y", 40]],
]
INIT = {"catalog": st.sampled_from(SCHEMAS)}
COMMANDS = {
    "stage": {"row": st.sampled_from(QUERIED)},
    "alter": {"catalog": st.sampled_from(SCHEMAS)},
    "refresh": {},
    "rewrite": {"reverse": st.booleans()},
    "unstage": {},
    "inspect": {},
}
QUERIES = ["published"]
ALLOWED_ERRORS = {}
MAX_STEPS = 12
EXAMPLES = []
SIGNATURE = """def start(catalog: list) -> dict
def stage(state: dict, row: list) -> tuple[dict, bool]
def alter(state: dict, catalog: list) -> tuple[dict, bool]
def refresh(state: dict) -> tuple[dict, dict | None]
def rewrite(state: dict, reverse: bool) -> tuple[dict, bool]
def unstage(state: dict) -> tuple[dict, bool]
def inspect(state: dict) -> tuple[dict, bool]
def published(state: dict) -> dict | None
"""
WORKFLOW = ("stage", "alter", "refresh")
# These are positive input domains, not observations or counterexamples.
WORKFLOW_DOMAINS = {"catalogs": SCHEMAS, "staged_rows": QUERIED}
FAULTS = ("position_after_alter", "stale_projection_after_alter")


def named_materialization(init, start, steps):
    schema = init["catalog"]
    staged, seen = None, None
    if start["published"] is not None:
        return False
    for entry in steps:
        op, args = entry["op"], entry["args"]
        if op == "stage":
            staged = dict(args["row"])
        elif op == "unstage":
            staged = None
        elif op == "alter":
            schema = args["catalog"]
        elif op == "refresh":
            expected = None if staged is None else {name: staged[name] for name in schema}
            if entry["result"] != expected:
                return False
            if expected is not None:
                seen = expected
        # Rewrite changes query representation only; existing data is immutable.
        if entry["after"]["published"] != seen:
            return False
    return True


RULES = [{"id": "stable_field_identity", "scope": "trace",
          "text": "Refresh returns the value for each current catalog name even after rewrites and reorders.",
          "check": named_materialization}]


def implementation(fault=None):
    def start(catalog):
        return dict(catalog=list(catalog), staged=None, last=None, staged_catalog=None)

    def stage(s, row):
        s["staged"] = row
        s["staged_catalog"] = s["catalog"][:]
        return s, True

    def alter(s, catalog):
        s["catalog"] = list(catalog)
        return s, True

    def rewrite(s, reverse):
        if s["staged"] is not None:
            s["staged"] = sorted(s["staged"], key=lambda pair: pair[0], reverse=reverse)
        return s, True

    def unstage(s):
        s["staged"] = None
        return s, True

    def refresh(s):
        row = s["staged"]
        if row is None:
            return s, None
        catalog = s["catalog"]
        if catalog != s["staged_catalog"]:
            if fault == "position_after_alter":
                physical = [value for field, value in row if field in catalog]
                s["last"] = dict(zip(catalog, physical))
                return s, s["last"]
            if fault == "stale_projection_after_alter":
                catalog = s["staged_catalog"]
        positions = {field: index for index, (field, _) in enumerate(row)}
        s["last"] = {field: row[positions[field]][1] for field in catalog}
        return s, s["last"]

    return dict(start=start, stage=stage, alter=alter, rewrite=rewrite, unstage=unstage,
                refresh=refresh, inspect=lambda s: (s, True), published=lambda s: s["last"])


DIRECT = {
    "position_after_alter": {"init": {"catalog": SCHEMAS[0]}, "ops": [
        ("stage", {"row": QUERIED[0]}), ("alter", {"catalog": SCHEMAS[1]}),
        ("inspect", {}), ("refresh", {}),
    ]},
    "stale_projection_after_alter": {"init": {"catalog": SCHEMAS[1]}, "ops": [
        ("stage", {"row": QUERIED[1]}), ("alter", {"catalog": SCHEMAS[2]}),
        ("rewrite", {"reverse": True}), ("refresh", {}),
    ]},
}

NORMAL = [
    {"init": {"catalog": SCHEMAS[0]}, "ops": [
        ("stage", {"row": QUERIED[0]}), ("rewrite", {"reverse": True}), ("refresh", {}),
        ("unstage", {}), ("refresh", {}),
    ]},
    {"init": {"catalog": SCHEMAS[0]}, "ops": [
        ("alter", {"catalog": SCHEMAS[1]}), ("stage", {"row": QUERIED[2]}), ("refresh", {}),
        ("alter", {"catalog": SCHEMAS[3]}), ("stage", {"row": QUERIED[3]}), ("refresh", {}),
    ]},
]

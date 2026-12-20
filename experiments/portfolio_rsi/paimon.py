"""Behavioral model for apache/paimon#11948, not an upstream integration test."""
from hypothesis import strategies as st

KIND = "machine"
NAME = "delta_scan_model"
DESCRIPTION = "Latest-delta is refused for data evolution. Full scan keeps untouched columns and stable row IDs."
SIGNATURE = """
def start(evolution: bool) -> dict
def append(state: dict, row: dict) -> tuple[dict, str]
def patch(state: dict, field: dict) -> tuple[dict, str]
def compact(state: dict) -> tuple[dict, str]
def scan(state: dict, delta: bool) -> tuple[dict, list]
def contents(state: dict) -> list
"""
INIT = {"evolution":st.booleans()}
COMMANDS = {"append":{"row":st.sampled_from(({"id":1,"x":5,"y":9},{"id":2,"x":0,"y":8},
                                            {"id":1,"x":1,"y":3}))},
            "patch":{"field":st.sampled_from(({"id":1,"x":0},{"id":1,"y":7},
                                             {"id":2,"x":4},{"id":2,"y":0}))},
            "compact":{}, "scan":{"delta":st.booleans()}}
QUERIES = ["contents"]
ALLOWED_ERRORS = {}
MAX_STEPS = 12
EXAMPLES = []

def expected_step(s):
    b = s["before"]["contents"]
    fields = {"id":0,"x":1,"y":2}
    a = s["args"]
    op = s["op"]
    if op == "scan":
        if not a["delta"]:
            want = b[0]
        elif s["init"]["evolution"]:
            want = ["unsupported"]
        else:
            want = b[1] if b[2] == "append" else []
        return s["result"] == want and s["after"]["contents"] == b
    rows = [r[:] for r in b[0]]
    if op == "append":
        row = [a["row"][k] for k in fields]
        rows = [r for r in rows if r[0] != row[0]] + [row]
        want = [sorted(rows), [row], "append"]
        result = "ok"
    elif op == "patch":
        patch = a["field"]
        hit = next((r for r in rows if r[0] == patch["id"]), None)
        result = "ok" if hit is not None and s["init"]["evolution"] else "rejected"
        if result == "ok":
            for key in set(patch)-{"id"}:
                hit[fields[key]] = patch[key]
        want = [sorted(rows), [], "patch"] if result == "ok" else b
    else:
        want, result = [sorted(rows), [], "compact"], "ok"
    return s["result"] == result and s["after"]["contents"] == want

RULES = [{"id":"P1","scope":"trace","text":"Start empty","check":lambda init,start,steps:start == {"contents":[[],[],"empty"]}},
         {"id":"P2","text":"Full scan preserves row identity; delta observes only an allowed latest snapshot","check":expected_step}]

FAULTS = ("delta_admits_evolution", "patch_drops_id", "patch_erases_other_field", "compact_keeps_delta",
          "delta_returns_full", "patch_writes_on_ordinary", "delta_reads_empty_as_unsupported",
          "scan_clears_delta", "append_duplicates", "overwrite_after_patch", "compact_drops_zero", "remember_prior_append")

def implementation(fault=None):
    def start(evolution):
        return {"e":evolution,"rows":{},"delta":[],"last":"empty","old":[]}
    def contents(state):
        return [sorted(state["rows"].values()), state["delta"], state["last"]]
    def append(state, row):
        key = row["id"]
        value = [key,row["x"],row["y"]]
        rows = dict(state["rows"])
        if fault == "append_duplicates" and key in rows:
            rows[(key,"old")] = rows[key]
        if fault == "overwrite_after_patch" and state["last"] == "patch":
            rows = {}
        rows[key] = value
        return dict(state,rows=rows,delta=[value],last="append",old=[value]), "ok"
    def patch(state, field):
        k = field["id"]
        if k not in state["rows"] or (not state["e"] and fault != "patch_writes_on_ordinary"):
            return state, "rejected"
        prior = state["rows"][k]
        val = [k,field.get("x",prior[1]),field.get("y",prior[2])]
        if fault == "patch_drops_id": val[0] = 0
        if fault == "patch_erases_other_field":
            val[1] = field.get("x",0)
            val[2] = field.get("y",0)
        return dict(state,rows=dict(state["rows"]) | {k:val},delta=[],last="patch"), "ok"
    def compact(state):
        rows = state["rows"]
        if fault == "compact_drops_zero":
            rows = {k:v for k,v in rows.items() if 0 not in v}
        return dict(state,rows=rows,delta=state["delta"] if fault == "compact_keeps_delta" else [],last="compact"), "ok"
    def scan(state, delta):
        b = contents(state)
        if not delta or fault == "delta_returns_full":
            return state,b[0]
        if state["e"]:
            return state, ([] if fault == "delta_admits_evolution" else ["unsupported"])
        if state["last"] == "empty" and fault == "delta_reads_empty_as_unsupported":
            return state, ["unsupported"]
        if state["last"] == "append":
            return (dict(state,delta=[]) if fault == "scan_clears_delta" else state),b[1]
        return state,(state["old"] if fault == "remember_prior_append" else [])
    return {"start":start,"append":append,"patch":patch,"compact":compact,"scan":scan,"contents":contents}

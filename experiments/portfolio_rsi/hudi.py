"""Behavioral model for apache/hudi#20895, not an upstream integration test."""
from hypothesis import strategies as st

KIND = "machine"
NAME = "merge_model"
DESCRIPTION = "Only accepted rows enter an insert-only MERGE. Duplicate composite keys reject the whole batch."
SIGNATURE = """
def start(global_index: bool) -> dict
def merge(state: dict, rows: list) -> tuple[dict, str]
def drop(state: dict, part: str, tenant: str, code: str | None) -> tuple[dict, bool]
def snapshot(state: dict) -> list
"""
def row(part, tenant, code, take=True):
    return [part, tenant, code, take]

A = row("p", "a", None)
B = row("p", "a", "")
C = row("p", "b", "1")
D = row("q", "a", None)
E = row("q", "b", "1")
F = row("p", "a", None, False)
G = row("p", "a", "2")
BATCHES = [[A], [B], [C], [D], [E], [A, A], [A, F], [F, A], [A, B], [A, D],
           [C, A, A], [A, A, C], [F, F], [], [A, G], [A, C], [B, B]]
INIT = {"global_index": st.booleans()}
COMMANDS = {"merge": {"rows": st.sampled_from(BATCHES)},
            "drop": {"part": st.sampled_from(("p", "q")), "tenant": st.sampled_from(("a", "b")),
                     "code": st.sampled_from((None, "", "1", "2"))}}
QUERIES = ["snapshot"]
ALLOWED_ERRORS = {}
MAX_STEPS = 12
EXAMPLES = []

def sortrows(rows):
    return sorted(rows, key=repr)

def reference_step(s):
    current = s["before"]["snapshot"]
    if s["op"] == "drop":
        a = s["args"]
        item = [a["part"], a["tenant"], a["code"]]
        wanted = [r for r in current if r != item]
        return s["after"]["snapshot"] == wanted and s["result"] == (len(wanted) != len(current))
    incoming = [r[:3] for r in s["args"]["rows"] if r[3]]
    keys = [tuple(r[1:] if s["init"]["global_index"] else r) for r in current + incoming]
    reject = len(keys) != len(set(keys))
    return (s["result"] == ("duplicate" if reject else "ok")
            and s["after"]["snapshot"] == (current if reject else sortrows(current + incoming)))

RULES = [{"id":"A1","scope":"trace","text":"Start empty","check":lambda init, start, steps: start == {"snapshot":[]}},
         {"id":"A2","text":"Duplicate-key rejection must leave the committed table unchanged","check":reference_step}]

FAULTS = ("null_skips_duplicate", "ignored_rows_checked", "empty_equals_null", "always_local",
          "always_global", "partial_commit", "collapse_batch", "existing_overwrite",
          "drop_keeps_row", "first_clause_incorrect", "cross_tenant_conflict", "late_null_with_payload")
TRAIN = FAULTS[:7]

def implementation(fault=None):
    def start(global_index):
        return {"g":global_index, "rows":[]}
    def snapshot(state):
        return sortrows(state["rows"])
    def drop(state, part, tenant, code):
        before = state["rows"]
        kept = [r for r in before if r != [part,tenant,code]]
        return dict(state, rows=before if fault == "drop_keeps_row" else kept), kept != before
    def merge(state, rows):
        g = state["g"]
        if fault == "always_local": g = False
        if fault == "always_global": g = True
        incoming = [r[:3] for r in rows if r[3] or fault == "ignored_rows_checked"]
        if fault == "first_clause_incorrect" and rows and not rows[0][3]:
            incoming = []
        live = state["rows"][:]
        def key(r):
            value = r[2]
            if fault == "empty_equals_null" and value == "": value = None
            return (None if g else r[0], None if fault == "cross_tenant_conflict" else r[1], value)
        before = {key(r) for r in live}
        seen = set(before)
        for r in incoming:
            k = key(r)
            ignore = (fault == "null_skips_duplicate" and r[2] is None
                      or fault == "late_null_with_payload" and r[2] is None and len(incoming) >= 3 and len(live) >= 1)
            if k in seen and not ignore:
                if fault == "collapse_batch" and k not in before:
                    continue
                if fault == "existing_overwrite" and k in before:
                    live = [x for x in live if key(x) != k] + [r]
                    continue
                return (dict(state, rows=live) if fault == "partial_commit" else state), "duplicate"
            live.append(r)
            seen.add(k)
        return dict(state, rows=live), "ok"
    return {"start":start, "merge":merge, "drop":drop, "snapshot":snapshot}

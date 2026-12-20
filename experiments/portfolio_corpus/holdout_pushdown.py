"""In-memory ordinal defaults and early-filter parity (ClickHouse #133120)."""
from hypothesis import strategies as st


KIND = "machine"
NAME = "ordinal_default_filter"
DESCRIPTION = "Filtering must preserve the ordinal defaults of the original ordered snapshot."
SHAPES = ((90, 91, 92, 93), (41, 42, 43), (9, 19, 29, 39, 49))
FILTERS = ("all", "odd", "tail")
INIT = {}
COMMANDS = {
    "load": {"shape": st.integers(0, len(SHAPES) - 1)}, "alter": {},
    "lookup": {"early": st.booleans(), "select": st.sampled_from(FILTERS)},
    "rewrite": {}, "count": {}, "pending": {},
}
QUERIES = []
ALLOWED_ERRORS = {}
MAX_STEPS = 12
EXAMPLES = []
SIGNATURE = """def start() -> dict
def load(state: dict, shape: int) -> tuple[dict, bool]
def alter(state: dict) -> tuple[dict, bool]
def lookup(state: dict, early: bool, select: str) -> tuple[dict, list]
def rewrite(state: dict) -> tuple[dict, bool]
def count(state: dict) -> tuple[dict, int]
def pending(state: dict) -> tuple[dict, bool]"""
WORKFLOW = ("load", "alter", "lookup")
NEIGHBORS = ("count", "pending", "rewrite")
STATE_METADATA = {
    "source_order": "Stable row IDs follow source snapshot order.",
    "row_population": {"operation": "load", "dimension": "shape"},
    "selection": {"operation": "lookup", "dimension": "select", "values": list(FILTERS)},
    "execution": {"operation": "lookup", "dimension": "early", "values": [False, True]},
}
FAULTS = ("push_on_stale_column_presence", "reader_uses_old_value", "rewrite_loses_default")


def reference(_init, _start, steps):
    original = ()
    readded = awaiting = False
    for step in steps:
        op, a, got = step["op"], step["args"], step["result"]
        if op == "load":
            original = SHAPES[a["shape"]]
            readded = awaiting = False
        elif op == "alter":
            readded = awaiting = True
        elif op == "rewrite":
            awaiting = False
        elif op == "count" and got != len(original):
            return False
        elif op == "pending" and got != awaiting:
            return False
        elif op == "lookup":
            n = len(original)
            selects = {"all": range(n), "odd": range(1, n, 2), "tail": range(n // 2, n)}
            answer = [[i, i if readded else original[i]] for i in selects[a["select"]]]
            if got != answer:
                return False
    return True


RULES = [{"id": "source_order_parity", "scope": "trace", "check": reference,
          "text": "Evaluate the ordinal in source order, then select requested row identities."}]


def implementation(fault=None):
    def start():
        return dict(stored=[], pending=False)

    def load(s, shape):
        return dict(stored=list(SHAPES[shape]), pending=False), True

    def alter(s):
        s["pending"] = True
        return s, True

    def rewrite(s):
        if s["pending"] and fault != "rewrite_loses_default":
            s["stored"] = list(range(len(s["stored"])))
        s["pending"] = False
        return s, True

    def lookup(s, early, select):
        n = len(s["stored"])
        rows = list(enumerate(s["stored"]))

        def selected(row):
            return select == "all" or (row % 2 == 1 if select == "odd" else row >= n//2)

        may_push = not s["pending"] or fault == "push_on_stale_column_presence"
        if early and may_push:
            rows = [(i, v) for i, v in rows if selected(i)]
        use_default = s["pending"] and fault != "reader_uses_old_value"
        evaluated = [[i, ordinal if use_default else v] for ordinal, (i,v) in enumerate(rows)]
        return s, [row for row in evaluated if selected(row[0])]

    return dict(start=start, load=load, alter=alter, rewrite=rewrite, lookup=lookup,
                count=lambda s: (s, len(s["stored"])), pending=lambda s: (s, s["pending"]))


def trace(*actions):
    return {"init": {}, "ops": [(a, {}) if isinstance(a, str) else a for a in actions]}


LOAD = ("load", {"shape": 0})
EARLY = ("lookup", {"early": True, "select": "tail"})
LATE = ("lookup", {"early": False, "select": "tail"})
DIRECT = {
    "push_on_stale_column_presence": trace(LOAD, "alter", "count", EARLY),
    "reader_uses_old_value": trace(LOAD, "alter", "pending", LATE),
    "rewrite_loses_default": trace(LOAD, "alter", "rewrite", EARLY),
}

if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from goetia import conjuration, machine
    model = sys.modules[__name__]

    def passes(impl, run):
        red = machine.Reduced(model, conjuration._type_check, impl)
        trace_result = red.call(**run)
        return all(rule["check"](run, trace_result) for rule in red.RULES)

    unaffected = trace(LOAD, "count", EARLY, LATE, "rewrite", "pending")
    for fault, inp in DIRECT.items():
        assert machine.valid_plan(machine.sample_pool(model), inp), fault
        assert passes(implementation(), inp), fault
        assert not passes(implementation(fault), inp), fault
        assert passes(implementation(fault), unaffected), fault
        print(fault, "distinguished; normal control passed")

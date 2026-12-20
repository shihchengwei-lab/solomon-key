"""Local row predicate/index parity, inspired by ClickHouse #133245."""
from hypothesis import strategies as st


KIND = "machine"
NAME = "rendered_row_filter"
DESCRIPTION = "An optimization must preserve matching row identities across display settings."
INIT = {"populated": st.booleans()}
VALUES = (123000, 42000, 100021, 240000)
KEYS = ("0.123000", "0.123", "0.042000", "0.042", "0.100021", "0.240000", "0.240")
COMMANDS = {"build": {}, "set_format": {"short": st.booleans()},
            "lookup": {"key": st.sampled_from(KEYS)},
            "append": {"value": st.sampled_from(VALUES)},
            "erase": {"row_id": st.integers(0, 5)}, "count": {}}
QUERIES = []
ALLOWED_ERRORS = {}
MAX_STEPS = 12
EXAMPLES = []
SIGNATURE = """def start(populated: bool) -> dict
def build(state: dict) -> tuple[dict, bool]
def set_format(state: dict, short: bool) -> tuple[dict, bool]
def lookup(state: dict, key: str) -> tuple[dict, list]
def append(state: dict, value: int) -> tuple[dict, int]
def erase(state: dict, row_id: int) -> tuple[dict, bool]
def count(state: dict) -> tuple[dict, int]"""
WORKFLOW = ("build", "set_format", "lookup")
NEIGHBORS = ("append", "erase", "count")
FAULTS = ("prune_with_wrong_representation", "stale_index_after_append", "wrong_scan_representation")


def parity(init, _start, steps):
    """Reference never uses a pruning index or its canonical rendering path."""
    cells = list(VALUES[:3]) if init["populated"] else []
    short = False
    for step in steps:
        op, a, result = step["op"], step["args"], step["result"]
        if op == "set_format":
            short = a["short"]
        elif op == "append":
            if result != len(cells):
                return False
            cells.append(a["value"])
        elif op == "erase":
            row = a["row_id"]
            existed = row < len(cells) and cells[row] is not None
            if existed:
                cells[row] = None
            if result != existed:
                return False
        elif op == "count":
            if result != sum(v is not None for v in cells):
                return False
        elif op == "lookup":
            matched = []
            for i, value in enumerate(cells):
                if value is None:
                    continue
                precision = 3 if short and value % 1000 == 0 else 6
                frac = value // 1000 if precision == 3 else value
                if "0.%0*d" % (precision, frac) == a["key"]:
                    matched.append(i)
            if result != matched:
                return False
    return True


RULES = [{"id": "render_parity", "scope": "trace", "check": parity,
          "text": "An indexed lookup matches the exact rendered row filter."}]


def render(value, short=False):
    encoded = f"0.{value:06d}"
    return encoded[:-3] if short and encoded.endswith("000") else encoded


def implementation(fault=None):
    def start(populated):
        rows = dict(enumerate(VALUES[:3])) if populated else {}
        return dict(rows=rows, next_id=len(rows), short=False, index=None)

    def build(s):
        fresh = {}
        for i, value in s["rows"].items():
            fresh.setdefault(render(value), []).append(i)
        s["index"] = fresh
        return s, True

    def set_format(s, short):
        s["short"] = short
        return s, True

    def lookup(s, key):
        short = s["short"]
        eligible = s["index"] is not None and (not short or fault == "prune_with_wrong_representation")
        candidates = s["index"].get(key, ()) if eligible else s["rows"]
        scanner_mode = short and fault != "wrong_scan_representation"
        return s, sorted(i for i in candidates
                         if i in s["rows"] and render(s["rows"][i], scanner_mode) == key)

    def append(s, value):
        i = s["next_id"]
        s["rows"][i] = value
        s["next_id"] = i + 1
        if fault != "stale_index_after_append":
            s["index"] = None
        return s, i

    def erase(s, row_id):
        return s, s["rows"].pop(row_id, None) is not None

    return dict(start=start, build=build, set_format=set_format, lookup=lookup, append=append,
                erase=erase, count=lambda s: (s, len(s["rows"])))


def trace(populated, *actions):
    return {"init": {"populated": populated},
            "ops": [(a, {}) if isinstance(a, str) else a for a in actions]}


SHORT = ("set_format", {"short": True})
FULL = ("set_format", {"short": False})
APPEND = ("append", {"value": 240000})
QUERY = ("lookup", {"key": "0.123"})
DIRECT = {
    "prune_with_wrong_representation": trace(True, "build", SHORT, "count", QUERY),
    "stale_index_after_append": trace(True, "build", APPEND, FULL, ("lookup", {"key": "0.240000"})),
    "wrong_scan_representation": trace(True, "build", SHORT, ("erase", {"row_id": 2}), QUERY),
}


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from goetia import conjuration, machine
    model = sys.modules[__name__]

    def passes(impl, run):
        reduced = machine.Reduced(model, conjuration._type_check, impl)
        observed = reduced.call(**run)
        return all(rule["check"](run, observed) for rule in reduced.RULES)

    normal = trace(True, APPEND, "build", SHORT, FULL, ("lookup", {"key": "0.240000"}),
                   ("erase", {"row_id": 3}), ("lookup", {"key": "0.240000"}))
    for fault, direct in DIRECT.items():
        assert machine.valid_plan(machine.sample_pool(model), direct), fault
        assert passes(implementation(), direct), fault
        assert not passes(implementation(fault), direct), fault
        assert passes(implementation(fault), normal), fault
        print(fault, "distinguished; normal control passed")

"""Independent toy pagination holdout from Apache Pinot #20401."""
from collections import Counter

from hypothesis import strategies as st

KIND = "machine"
NAME = "aggregate_page_equivalence"
DESCRIPTION = "Changing evaluators must not change the ordered, filtered aggregate page."
SIGNATURE = """
def start() -> dict
def load(state: dict, layout: str) -> tuple[dict, bool]
def switch(state: dict, optimized: bool) -> tuple[dict, bool]
def inspect(state: dict) -> tuple[dict, bool]
def clear(state: dict) -> tuple[dict, bool]
def page(state: dict, wanted: int, offset: int, limit: int) -> tuple[dict, list]
def snapshot(state: dict) -> dict
"""
LAYOUTS = {
    "late": [["a", "b", "c", "d"], ["a", "b", "c", "e", "f"]],
    "early": [["a", "b", "c"], ["c", "d"]],
    "shared": [["a", "c", "d"], ["a", "c", "d", "f"]],
}
INIT = {}
COMMANDS = {
    "load": {"layout": st.sampled_from(tuple(LAYOUTS))},
    "inspect": {},
    "switch": {"optimized": st.booleans()},
    "clear": {},
    "page": {"wanted": st.sampled_from((1, 2)), "offset": st.integers(0, 2),
             "limit": st.integers(1, 2)},
}
QUERIES = ["snapshot"]
ALLOWED_ERRORS = {}
MAX_STEPS = 12
EXAMPLES = []
WORKFLOW = ("load", "switch", "page")
MODE_TOGGLE = "optimized"
FAULTS = ("trim_before_having",)
DIRECT = {"init": {}, "ops": [
    ("load", {"layout": "late"}), ("switch", {"optimized": True}),
    ("page", {"wanted": 1, "offset": 1, "limit": 1}),
]}


def check_trace(_init, initial, steps):
    flat = []
    optimized = False
    if initial["snapshot"] != {"row_count": 0, "optimized": False}:
        return False
    for step in steps:
        op, args = step["op"], step["args"]
        expected = True
        if op == "load":
            flat = [key for shard in LAYOUTS[args["layout"]] for key in shard]
        elif op == "switch":
            optimized = args["optimized"]
        elif op == "clear":
            flat = []
        elif op == "page":
            eligible = sorted(k for k in set(flat) if flat.count(k) == args["wanted"])
            expected = eligible[args["offset"]:args["offset"] + args["limit"]]
        if step["result"] != expected or step["after"]["snapshot"] != {
            "row_count": len(flat), "optimized": optimized
        }:
            return False
    return True


RULES = [{"id": "equivalent_aggregate_pages", "scope": "trace",
          "text": "Both evaluators merge groups, filter by aggregate count, then order and slice.",
          "check": check_trace}]


def implementation(fault=None):
    if fault is not None and fault not in FAULTS:
        raise ValueError(fault)

    def start():
        return {"shards": [], "optimized": False}

    def load(state, layout):
        return {**state, "shards": LAYOUTS[layout]}, True

    def switch(state, optimized):
        return {**state, "optimized": optimized}, True

    def inspect(state):
        return state, True

    def clear(state):
        return {**state, "shards": []}, True

    def page(state, wanted, offset, limit):
        counts = Counter()
        for shard in state["shards"]:
            counts.update(shard)
        if not state["optimized"]:
            qualifying = (key for key, count in counts.items() if count == wanted)
            return state, sorted(qualifying)[offset:offset + limit]
        ordered = sorted(counts)
        if fault == "trim_before_having":
            ordered = ordered[:max(4, offset + limit)]
        # A correct optimized evaluator can stop after enough *eligible* groups.
        eligible = []
        for key in ordered:
            if counts[key] == wanted:
                eligible.append(key)
                if len(eligible) == offset + limit:
                    break
        return state, eligible[offset:]

    def snapshot(state):
        return {"row_count": sum(len(s) for s in state["shards"]),
                "optimized": state["optimized"]}

    return {"start": start, "load": load, "switch": switch, "inspect": inspect,
            "clear": clear, "page": page, "snapshot": snapshot}

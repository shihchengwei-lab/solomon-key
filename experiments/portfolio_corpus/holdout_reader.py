"""Independent Prometheus #20561 reduction: one retained stream, no upstream I/O."""
from hypothesis import strategies as st

KIND = "machine"
NAME = "reader_retention_boundary"
DESCRIPTION = "Keep the first read boundary and already-delivered identities across rotation and resume."
INIT = {"cutoff": st.sampled_from((10, 20))}
COMMANDS = {
    "capture": {},
    "rotate": {"through": st.sampled_from((0, 1, 2, 3))},
    "resume": {},
    "append": {"timestamp": st.sampled_from((0, 4, 12, 24))},
    "drain_one": {},
    "inspect": {},
}
QUERIES = ["received"]
ALLOWED_ERRORS = {}
MAX_STEPS = 12
EXAMPLES = []
SIGNATURE = """def start(cutoff: int) -> dict
def capture(state: dict) -> tuple[dict, bool]
def rotate(state: dict, through: int) -> tuple[dict, bool]
def resume(state: dict) -> tuple[dict, list]
def append(state: dict, timestamp: int) -> tuple[dict, int]
def drain_one(state: dict) -> tuple[dict, list]
def inspect(state: dict) -> tuple[dict, bool]
def received(state: dict) -> list
"""
SOURCE = "https://github.com/prometheus/prometheus/pull/20561"
WORKFLOW = ("capture", "rotate", "resume")
FAULTS = ("resnapshot_after_rotation", "forget_delivered_on_rotation")


def history_rule(init, start, steps):
    retained = [(1, 2), (2, 12), (3, 18)]
    next_id = 4
    first_end = None
    delivered = []
    if start["received"] != []:
        return False
    for step in steps:
        op, args = step["op"], step["args"]
        if op == "capture" and first_end is None:
            first_end = next_id - 1
        elif op == "append":
            retained.append((next_id, args["timestamp"]))
            if step["result"] != next_id:
                return False
            next_id += 1
        elif op == "rotate":
            retained = [(i, ts) for i, ts in retained if i > args["through"]]
        elif op in ("resume", "drain_one"):
            eligible = [] if first_end is None else [
                i for i, ts in retained
                if i not in delivered and (i > first_end or ts >= init["cutoff"])
            ]
            if op == "drain_one":
                eligible = eligible[:1]
            if step["result"] != eligible:
                return False
            delivered.extend(eligible)
        if step["after"]["received"] != delivered:
            return False
    return True


RULES = [{"id": "stable_read_boundary", "scope": "trace",
          "text": "A retry sends eligible unread records exactly once, despite retention rotation.",
          "check": history_rule}]


def implementation(fault=None):
    def start(cutoff):
        return dict(cutoff=cutoff, records={1: 2, 2: 12, 3: 18}, tip=3,
                    boundary=None, rotated=False, last=0, delivered=[])

    def capture(s):
        if s["boundary"] is None:
            s["boundary"] = s["tip"]
        return s, True

    def rotate(s, through):
        before = len(s["records"])
        s["records"] = {i: value for i, value in s["records"].items() if i > through}
        if len(s["records"]) != before:
            s["rotated"] = True
            if fault == "forget_delivered_on_rotation":
                s["last"] = 0
        return s, True

    def push(s, timestamp):
        s["tip"] += 1
        s["records"][s["tip"]] = timestamp
        return s, s["tip"]

    def consume(s, single=False, retry=False):
        boundary = s["boundary"]
        if boundary is None:
            return s, []
        if retry and s["rotated"] and fault == "resnapshot_after_rotation":
            boundary = s["tip"]
        out = []
        for position, ts in s["records"].items():
            if position <= s["last"]:
                continue
            if position > boundary or ts >= s["cutoff"]:
                out.append(position)
                if single:
                    break
        if out:
            s["last"] = out[-1]
            s["delivered"].extend(out)
        if retry:
            s["rotated"] = False
        return s, out

    return dict(start=start, capture=capture, rotate=rotate, append=push,
                resume=lambda s: consume(s, retry=True),
                drain_one=lambda s: consume(s, single=True),
                inspect=lambda s: (s, True), received=lambda s: list(s["delivered"]))


DIRECT = {
    "resnapshot_after_rotation": {"init": {"cutoff": 20}, "ops": [
        ("capture", {}), ("append", {"timestamp": 4}), ("rotate", {"through": 2}),
        ("inspect", {}), ("resume", {}), ("resume", {}),
    ]},
    "forget_delivered_on_rotation": {"init": {"cutoff": 10}, "ops": [
        ("capture", {}), ("drain_one", {}), ("rotate", {"through": 1}), ("resume", {}),
    ]},
}

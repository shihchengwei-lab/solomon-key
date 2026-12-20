"""Local delayed-work holdout inspired by Pulsar #27666; no service involved."""
from hypothesis import strategies as st


KIND = "machine"
NAME = "deferred_work_during_clear"
DESCRIPTION = "A completed clear keeps delayed identities and admits new work once."
INIT = {"with_preserved": st.booleans()}
TICKETS = st.sampled_from((2, 3, 4))
COMMANDS = {"begin_clear": {}, "enqueue": {"ticket": TICKETS},
            "end_clear": {}, "drain": {}, "cancel": {"ticket": TICKETS},
            "peek": {}}
QUERIES = []
ALLOWED_ERRORS = {}
MAX_STEPS = 12
EXAMPLES = []
SIGNATURE = """def start(with_preserved: bool) -> dict
def begin_clear(state: dict) -> tuple[dict, bool]
def enqueue(state: dict, ticket: int) -> tuple[dict, bool]
def end_clear(state: dict) -> tuple[dict, bool]
def drain(state: dict) -> tuple[dict, list]
def cancel(state: dict, ticket: int) -> tuple[dict, bool]
def peek(state: dict) -> tuple[dict, bool]"""
WORKFLOW = ("begin_clear", "end_clear", "drain")
NEIGHBORS = ("enqueue", "cancel", "peek")
FAULTS = ("erase_arrival", "omit_preserved", "publish_twice")


def conservation(init, _start, steps):
    scheduled = {0, 1} if init["with_preserved"] else {0}
    clearing = False
    for step in steps:
        op, args, got = step["op"], step["args"], step["result"]
        if op == "begin_clear":
            if not clearing:
                scheduled.discard(0)
            clearing = True
        elif op == "end_clear":
            clearing = False
        elif op == "enqueue":
            scheduled.add(args["ticket"])
        elif op == "cancel":
            scheduled.discard(args["ticket"])
        elif op == "peek":
            if got != clearing:
                return False
        elif op == "drain":
            if got != ([] if clearing else sorted(scheduled)):
                return False
            if not clearing:
                scheduled.clear()
    return True


RULES = [{"id": "retained_once", "scope": "trace", "check": conservation,
          "text": "Once clear settles, drain preserves eligible work without duplicates."}]


def implementation(fault=None):
    def start(with_preserved):
        return dict(active=[0, 1] if with_preserved else [0], deferred=[], clearing=False)

    def begin_clear(s):
        if not s["clearing"]:
            s["clearing"] = True
            s["deferred"] = [t for t in s["active"] if t != 0 and
                             not (fault == "omit_preserved" and t == 1)]
        return s, True

    def enqueue(s, ticket):
        field = "deferred" if s["clearing"] and fault != "erase_arrival" else "active"
        bag = s[field]
        if ticket not in bag or (fault == "publish_twice" and field == "deferred"):
            bag.append(ticket)
        return s, True

    def end_clear(s):
        if s["clearing"]:
            s.update(active=s["deferred"], deferred=[], clearing=False)
        return s, True

    def drain(s):
        if s["clearing"]:
            return s, []
        pending = sorted(s["active"])
        s["active"] = []
        return s, pending

    def cancel(s, ticket):
        for field in ("active", "deferred"):
            s[field] = [t for t in s[field] if t != ticket]
        return s, True

    return dict(start=start, begin_clear=begin_clear, enqueue=enqueue, end_clear=end_clear,
                drain=drain, cancel=cancel, peek=lambda s: (s, s["clearing"]))


def trace(with_preserved, *actions):
    return {"init": {"with_preserved": with_preserved},
            "ops": [(a, {}) if isinstance(a, str) else a for a in actions]}


RECEIVE = ("enqueue", {"ticket": 2})
DIRECT = {
    "erase_arrival": trace(True, "begin_clear", RECEIVE, "end_clear", "drain"),
    "omit_preserved": trace(True, "begin_clear", "end_clear", "drain"),
    "publish_twice": trace(False, "begin_clear", RECEIVE, RECEIVE, "end_clear", "drain"),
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

    normal = trace(False, "begin_clear", "peek", "end_clear", RECEIVE,
                   ("cancel", {"ticket": 3}), "drain", "drain")
    for fault, direct in DIRECT.items():
        assert machine.valid_plan(machine.sample_pool(model), direct), fault
        assert passes(implementation(), direct), fault
        assert not passes(implementation(fault), direct), fault
        assert passes(implementation(fault), normal), fault
        print(fault, "distinguished; normal control passed")

"""Toy cumulative donation limit: deliberately beyond a 12-step routine trace."""
KIND = "machine"
NAME = "nursery_deep_trial"
SIGNATURE = """
def start() -> dict
def add(state: dict) -> tuple[dict, str]
def tag(state: dict) -> tuple[dict, str]
def move(state: dict) -> tuple[dict, str]
def reserve(state: dict) -> tuple[dict, str]
def donate(state: dict) -> tuple[dict, str]
def visible(state: dict) -> list[int]
"""
DESCRIPTION = (
    "The nursery holds up to three plants across the bench and ready areas. "
    "Add a plant to the bench, tag it, then move it to ready. A ready plant must be "
    "reserved before donation. At most four plants can be donated in a run. "
    "Accepted commands return OK. A rejection returns its first failed guard name "
    "and changes nothing. visible returns bench, ready, donated, and reserved counts."
)
INIT = {}
COMMANDS = {name: {} for name in ("add", "tag", "move", "reserve", "donate")}
QUERIES = ["visible"]
MAX_STEPS = 12
START = (0, 0, 0, 0, 0)


def guards(s, action):
    bench, ready, donated, reserved, tags = s
    return {
        "add": {"has_space": bench + ready < 3},
        "tag": {"has_untagged": bench > tags},
        "move": {"has_tag": tags > 0},
        "reserve": {"has_free_ready": ready > reserved},
        "donate": {"has_reservation": reserved > 0, "donation_room": donated < 4},
    }[action[0]]


def step(s, action):
    if not all(guards(s, action).values()):
        return s
    b, r, d, q, t = s
    return {
        "add": (b + 1, r, d, q, t),
        "tag": (b, r, d, q, t + 1),
        "move": (b - 1, r + 1, d, q, t - 1),
        "reserve": (b, r, d, q + 1, t),
        "donate": (b, r - 1, d + 1, q - 1, t),
    }[action[0]]


def trace_check(init, start, steps):
    state = START
    if start != {"visible": list(state[:4])}:
        return False
    for fact in steps:
        action = (fact["op"], fact["args"])
        expected = next((k for k, passed in guards(state, action).items() if not passed), "OK")
        state = step(state, action)
        if fact["result"] != expected or fact["error"] or fact["after"] != {"visible": list(state[:4])}:
            return False
    return True


RULES = [{"id": "R1", "scope": "trace", "text": "Every acceptance, denial and count follows the nursery rules.",
          "check": trace_check}]
EXAMPLES = [{
    "init": {}, "start": {"visible": [0, 0, 0, 0]},
    "steps": [
        ("add", {}, "OK", {"visible": [1, 0, 0, 0]}),
        ("move", {}, "has_tag", {"visible": [1, 0, 0, 0]}),
        ("tag", {}, "OK", {"visible": [1, 0, 0, 0]}),
        ("move", {}, "OK", {"visible": [0, 1, 0, 0]}),
        ("reserve", {}, "OK", {"visible": [0, 1, 0, 1]}),
        ("donate", {}, "OK", {"visible": [0, 0, 1, 0]}),
    ],
}]
DEEP_MODEL = {"version": 1, "init": {}, "start": START,
              "actions": [(name, {}) for name in COMMANDS], "guards": guards, "step": step}

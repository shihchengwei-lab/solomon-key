def _copy(state):
    return {k: list(v) if isinstance(v, list) else v for k, v in state.items()}


def start(capacity: int) -> dict:
    return {"phase": "init", "capacity": capacity,
            "cache": [], "pending": [], "handles": [], "deleted": []}


def _load(s, key):
    """Load key into the cache; return True if it was already cached."""
    hit = key in s["cache"]
    if hit:
        s["cache"].remove(key)
    else:
        s["handles"].append(key)
    s["cache"].append(key)
    while len(s["cache"]) > s["capacity"]:
        victim = s["cache"].pop(0)
        s["pending"].append(victim)
        s["deleted"].append(victim)
    return hit


def _shutdown(s, new_phase):
    s.update(phase=new_phase, cache=[], pending=[], handles=[])


def _require(state, phase_name, op):
    if state["phase"] != phase_name:
        raise ValueError(f"{op} only allowed in {phase_name}")
    return _copy(state)


def restore(state: dict, key: str, ok: bool) -> tuple:
    s = _require(state, "init", "restore")
    if ok:
        _load(s, key)
    else:
        _shutdown(s, "failed")
    return s, None


def finish_init(state: dict) -> tuple:
    s = _require(state, "init", "finish_init")
    s["phase"] = "running"
    return s, None


def get(state: dict, key: str) -> tuple:
    s = _require(state, "running", "get")
    return s, _load(s, key)


def tick(state: dict) -> tuple:
    s = _copy(state)
    if s["phase"] not in ("init", "running"):
        return s, 0
    for key in s["pending"]:
        for bucket in (s["handles"], s["deleted"]):
            if key in bucket:
                bucket.remove(key)
    count = len(s["pending"])
    s["pending"] = []
    return s, count


def close(state: dict) -> tuple:
    s = _copy(state)
    if s["phase"] in ("init", "running"):
        _shutdown(s, "closed")
    return s, None


def phase(state: dict) -> str:
    return state["phase"]


def cached(state: dict) -> list:
    return list(state["cache"])


def pending(state: dict) -> list:
    return sorted(state["pending"])


def open_handles(state: dict) -> list:
    return sorted(state["handles"])


def deleted_files(state: dict) -> list:
    return sorted(state["deleted"])

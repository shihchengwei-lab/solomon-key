def _copy(state):
    return {
        "phase": state["phase"],
        "capacity": state["capacity"],
        "cache": list(state["cache"]),
        "pending": list(state["pending"]),
        "handles": list(state["handles"]),
        "deleted": list(state["deleted"]),
    }


def start(capacity: int) -> dict:
    return {
        "phase": "init",
        "capacity": capacity,
        "cache": [],
        "pending": [],
        "handles": [],
        "deleted": [],
    }


def _load(s, key):
    # s is already a private copy
    if key in s["cache"]:
        s["cache"].remove(key)
        s["cache"].append(key)
        return True
    s["cache"].append(key)
    s["handles"].append(key)
    while len(s["cache"]) > s["capacity"]:
        victim = s["cache"].pop(0)
        s["pending"].append(victim)
        s["deleted"].append(victim)
    return False


def _shutdown(s, new_phase):
    s["phase"] = new_phase
    s["cache"] = []
    s["pending"] = []
    s["handles"] = []


def restore(state: dict, key: str, ok: bool) -> tuple:
    if state["phase"] != "init":
        raise ValueError("restore only allowed in init")
    s = _copy(state)
    if ok:
        _load(s, key)
    else:
        _shutdown(s, "failed")
    return s, None


def finish_init(state: dict) -> tuple:
    if state["phase"] != "init":
        raise ValueError("finish_init only allowed in init")
    s = _copy(state)
    s["phase"] = "running"
    return s, None


def get(state: dict, key: str) -> tuple:
    if state["phase"] != "running":
        raise ValueError("get only allowed in running")
    s = _copy(state)
    hit = _load(s, key)
    return s, bool(hit)


def tick(state: dict) -> tuple:
    s = _copy(state)
    if s["phase"] not in ("init", "running"):
        return s, 0
    jobs = s["pending"]
    count = 0
    for key in jobs:
        if key in s["handles"]:
            s["handles"].remove(key)
        if key in s["deleted"]:
            s["deleted"].remove(key)
        count += 1
    s["pending"] = []
    return s, int(count)


def close(state: dict) -> tuple:
    s = _copy(state)
    if s["phase"] in ("init", "running"):
        _shutdown(s, "closed")
    return s, None


def phase(state: dict) -> str:
    return str(state["phase"])


def cached(state: dict) -> list:
    return list(state["cache"])


def pending(state: dict) -> list:
    return sorted(state["pending"])


def open_handles(state: dict) -> list:
    return sorted(state["handles"])


def deleted_files(state: dict) -> list:
    return sorted(state["deleted"])

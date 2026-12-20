def _copy(state):
    return {
        "capacity": state["capacity"],
        "blocks": {k: [v[0], v[1]] for k, v in state["blocks"].items()},
        "order": list(state["order"]),
        "has_pending": state["has_pending"],
        "pending": state["pending"],
        "used": state["used"],
    }


def start(capacity: int) -> dict:
    return {
        "capacity": capacity,
        "blocks": {},
        "order": [],
        "has_pending": False,
        "pending": "",
        "used": 0,
    }


def _remove(s, key):
    size = s["blocks"][key][0]
    del s["blocks"][key]
    s["order"] = [k for k in s["order"] if k != key]
    s["used"] = s["used"] - size
    return size


def put(state: dict, key: str, size: int, data: bool) -> tuple[dict, bool]:
    s = _copy(state)
    others = s["used"]
    if key in s["blocks"]:
        others = others - s["blocks"][key][0]
    if others + size > s["capacity"]:
        return s, False
    if key in s["blocks"]:
        _remove(s, key)
    s["blocks"][key] = [size, bool(data)]
    s["order"].append(key)
    s["used"] = s["used"] + size
    return s, True


def get(state: dict, key: str) -> tuple[dict, int]:
    s = _copy(state)
    if key not in s["blocks"]:
        return s, 0
    s["order"] = [k for k in s["order"] if k != key]
    s["order"].append(key)
    return s, int(s["blocks"][key][0])


def select(state: dict) -> tuple[dict, str]:
    s = _copy(state)
    if not s["order"]:
        s["has_pending"] = False
        s["pending"] = ""
        return s, ""
    key = s["order"][0]
    s["has_pending"] = True
    s["pending"] = key
    return s, key


def evict(state: dict) -> tuple[dict, int]:
    s = _copy(state)
    result = 0
    if s["has_pending"] and s["pending"] in s["blocks"]:
        result = _remove(s, s["pending"])
    s["has_pending"] = False
    s["pending"] = ""
    return s, int(result)


def drop(state: dict, key: str) -> tuple[dict, int]:
    s = _copy(state)
    if key not in s["blocks"]:
        return s, 0
    return s, int(_remove(s, key))


def used(state: dict) -> int:
    return int(state["used"])


def count(state: dict) -> int:
    return len(state["blocks"])


def data_count(state: dict) -> int:
    return sum(1 for v in state["blocks"].values() if v[1])


def contents(state: dict) -> dict[str, int]:
    return {k: int(state["blocks"][k][0]) for k in sorted(state["blocks"])}


def data_keys(state: dict) -> list[str]:
    return sorted(k for k, v in state["blocks"].items() if v[1])


def order(state: dict) -> list[str]:
    return list(state["order"])


def pending(state: dict) -> str:
    if state["has_pending"]:
        return state["pending"]
    return ""

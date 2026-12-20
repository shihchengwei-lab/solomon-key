# 正確版本：不另外記帳，大小、個數都從現在的區塊現算；順序用時間戳記
def start(capacity):
    return {"cap": capacity, "blocks": {}, "clock": 0, "pend": ""}


def _touch(state, key):
    state["clock"] += 1
    state["blocks"][key]["t"] = state["clock"]


def put(state, key, size, data):
    others = sum(b["size"] for k, b in state["blocks"].items() if k != key)
    if others + size > state["cap"]:
        return state, False
    state["blocks"][key] = {"size": size, "data": data, "t": 0}
    _touch(state, key)
    return state, True


def get(state, key):
    if key not in state["blocks"]:
        return state, 0
    _touch(state, key)
    return state, state["blocks"][key]["size"]


def select(state):
    keys = order(state)
    state["pend"] = keys[0] if keys else ""
    return state, state["pend"]


def evict(state):
    k, state["pend"] = state["pend"], ""
    if k in state["blocks"]:
        return state, state["blocks"].pop(k)["size"]
    return state, 0


def drop(state, key):
    if key in state["blocks"]:
        return state, state["blocks"].pop(key)["size"]
    return state, 0


def used(state):
    return sum(b["size"] for b in state["blocks"].values())


def count(state):
    return len(state["blocks"])


def data_count(state):
    return sum(1 for b in state["blocks"].values() if b["data"])


def contents(state):
    return {k: b["size"] for k, b in state["blocks"].items()}


def data_keys(state):
    return sorted(k for k, b in state["blocks"].items() if b["data"])


def order(state):
    return [k for k, b in sorted(state["blocks"].items(), key=lambda kv: kv[1]["t"])]


def pending(state):
    return state["pend"]

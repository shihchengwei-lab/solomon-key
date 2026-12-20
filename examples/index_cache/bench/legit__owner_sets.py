# 正確版本：不另外記開著的索引，從「誰擁有條目」現算；清理器用旗標記
def start(capacity):
    return {"cap": capacity, "phase": "init", "lru": [], "tasks": [], "files": []}


def _load(state, key):
    hit = key in state["lru"]
    state["lru"] = [k for k in state["lru"] if k != key] + [key]
    while len(state["lru"]) > state["cap"]:
        out = state["lru"].pop(0)
        state["tasks"].append(out)
        state["files"].append(out)
    return hit


def _stop(state, to):
    state["lru"], state["tasks"], state["phase"] = [], [], to


def restore(state, key, ok):
    if state["phase"] != "init":
        raise ValueError("phase")
    if ok:
        _load(state, key)
    else:
        _stop(state, "failed")
    return state, None


def finish_init(state):
    if state["phase"] != "init":
        raise ValueError("phase")
    state["phase"] = "running"
    return state, None


def get(state, key):
    if state["phase"] != "running":
        raise ValueError("phase")
    return state, _load(state, key)


def tick(state):
    if state["phase"] not in ("init", "running"):
        return state, 0
    n = len(state["tasks"])
    for k in state["tasks"]:
        state["files"].remove(k)
    state["tasks"] = []
    return state, n


def close(state):
    if state["phase"] in ("init", "running"):
        _stop(state, "closed")
    return state, None


def phase(state):
    return state["phase"]


def cached(state):
    return list(state["lru"])


def pending(state):
    return sorted(state["tasks"])


def open_handles(state):
    return sorted(state["lru"] + state["tasks"])


def deleted_files(state):
    return sorted(state["files"])

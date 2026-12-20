# 錯誤版本（PR #24292 修正前之一）：清理器在還原之後才啟動，還原途中被淘汰的條目關了索引、檔案改了名，卻沒有排刪除工作
def start(capacity):
    return {"cap": capacity, "phase": "init", "lru": [], "tasks": [], "handles": [], "files": [], "cleaner": False}


def _close(state, key):
    state["handles"].remove(key)


def _evict_one(state):
    out = state["lru"].pop(0)
    state["files"].append(out)
    if state["cleaner"]:
        state["tasks"].append(out)
    else:
        _close(state, out)


def _load(state, key):
    if key in state["lru"]:
        state["lru"].remove(key)
        state["lru"].append(key)
        pass
        return True
    state["lru"].append(key)
    state["handles"].append(key)
    while len(state["lru"]) > state["cap"]:
        _evict_one(state)
    return False


def _stop(state):
    for k in state["lru"] + state["tasks"]:
        _close(state, k)
    state["lru"] = []
    state["tasks"] = []
    state["cleaner"] = False


def restore(state, key, ok):
    if state["phase"] != "init":
        raise ValueError("not initializing")
    if not ok:
        _stop(state)
        state["phase"] = "failed"
        return state, None
    _load(state, key)
    return state, None


def finish_init(state):
    if state["phase"] != "init":
        raise ValueError("not initializing")
    state["phase"] = "running"
    state["cleaner"] = True
    return state, None


def get(state, key):
    if state["phase"] != "running":
        raise ValueError("not running")
    return state, _load(state, key)


def tick(state):
    if state["phase"] not in ("init", "running"):
        return state, 0
    done = state["tasks"]
    state["tasks"] = []
    for k in done:
        _close(state, k)
        state["files"].remove(k)
    return state, len(done)


def close(state):
    if state["phase"] not in ("init", "running"):
        return state, None
    _stop(state)
    state["phase"] = "closed"
    return state, None


def phase(state):
    return state["phase"]


def cached(state):
    return list(state["lru"])


def pending(state):
    return sorted(state["tasks"])


def open_handles(state):
    return sorted(state["handles"])


def deleted_files(state):
    return sorted(state["files"])

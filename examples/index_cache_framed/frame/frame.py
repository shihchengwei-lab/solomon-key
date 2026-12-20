def start(capacity):
    return {"cap": capacity, "phase": "init", "lru": [], "tasks": [], "files": []}


def _load(state, key):
    hit = key in state["lru"]
    lru = [k for k in state["lru"] if k != key] + [key]
    tasks, files = list(state["tasks"]), list(state["files"])
    while True:
        more = over_capacity(len(lru), state["cap"])
        if type(more) is not bool:
            raise RuntimeError("over_capacity 必須回傳 True 或 False")
        if not more:
            break
        out = victim(list(lru))
        if out not in lru:
            raise RuntimeError("victim 必須回傳快取裡的一個鍵")
        lru = [k for k in lru if k != out]
        tasks.append(out)
        files.append(out)
    return dict(state, lru=lru, tasks=tasks, files=files), hit


def _stop(state, to):
    return dict(state, phase=to, lru=[], tasks=[])


def restore(state, key, ok):
    if state["phase"] != "init":
        raise ValueError("只能在 init 還原")
    if not ok:
        return _stop(state, "failed"), None
    return _load(state, key)[0], None


def finish_init(state):
    if state["phase"] != "init":
        raise ValueError("只能在 init 結束啟動")
    return dict(state, phase="running"), None


def get(state, key):
    if state["phase"] != "running":
        raise ValueError("只能在 running 取用")
    return _load(state, key)


def tick(state):
    if state["phase"] not in ("init", "running"):
        return state, 0
    files = list(state["files"])
    for k in state["tasks"]:
        files.remove(k)
    return dict(state, tasks=[], files=files), len(state["tasks"])


def close(state):
    if state["phase"] not in ("init", "running"):
        return state, None
    return _stop(state, "closed"), None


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

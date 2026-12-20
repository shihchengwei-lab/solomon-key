def start(capacity):
    return {"cap": capacity, "blocks": {}, "lru": [], "pend": ""}


def put(state, key, size, data):
    others = sum(b[0] for k, b in state["blocks"].items() if k != key)
    ok = fits(others, size, state["cap"])
    if type(ok) is not bool:
        raise RuntimeError("fits 必須回傳 True 或 False")
    if not ok:
        return state, False
    blocks = dict(state["blocks"])
    blocks[key] = (size, data)
    lru = [k for k in state["lru"] if k != key] + [key]
    return dict(state, blocks=blocks, lru=lru), True


def get(state, key):
    if key not in state["blocks"]:
        return state, 0
    return dict(state, lru=[k for k in state["lru"] if k != key] + [key]), state["blocks"][key][0]


def select(state):
    if not state["lru"]:
        return dict(state, pend=""), ""
    k = victim(list(state["lru"]))
    if k not in state["blocks"]:
        raise RuntimeError("victim 必須回傳順序裡的一個鍵")
    return dict(state, pend=k), k


def _remove(state, key):
    blocks = dict(state["blocks"])
    removed = blocks.pop(key)
    return dict(state, blocks=blocks, lru=[k for k in state["lru"] if k != key]), removed[0]


def evict(state):
    k = state["pend"]
    state = dict(state, pend="")
    if k not in state["blocks"]:
        return state, 0
    return _remove(state, k)


def drop(state, key):
    if key not in state["blocks"]:
        return state, 0
    return _remove(state, key)


def used(state):
    return sum(b[0] for b in state["blocks"].values())


def count(state):
    return len(state["blocks"])


def data_count(state):
    return sum(1 for b in state["blocks"].values() if b[1])


def contents(state):
    return {k: b[0] for k, b in state["blocks"].items()}


def data_keys(state):
    return sorted(k for k, b in state["blocks"].items() if b[1])


def order(state):
    return list(state["lru"])


def pending(state):
    return state["pend"]

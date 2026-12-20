# 錯誤版本：選中的鍵已經沒有區塊時，淘汰還是扣掉選中當時的大小和個數
def start(capacity):
    return {"cap": capacity, "map": {}, "data": {}, "lru": [], "used": 0, "n": 0, "nd": 0,
            "pend": "", "pend_size": 0, "pend_data": False}


def put(state, key, size, data):
    old = state["map"].get(key)
    others = state["used"] - (old if old is not None else 0)
    if others + size > state["cap"]:
        return state, False
    if old is not None:
        state["lru"].remove(key)
    state["map"][key] = size
    was_data = state["data"].get(key, False)
    state["data"][key] = data
    state["lru"].append(key)
    state["used"] += size
    if old is not None:
        state["used"] -= old
        state["nd"] += (1 if data else 0) - (1 if was_data else 0)
    else:
        state["n"] += 1
        if data:
            state["nd"] += 1
    
    return state, True


def get(state, key):
    if key not in state["map"]:
        return state, 0
    state["lru"].remove(key)
    state["lru"].append(key)
    return state, state["map"][key]


def select(state):
    k = state["lru"][0] if state["lru"] else ""
    state["pend"] = k
    state["pend_size"] = state["map"].get(k, 0)
    state["pend_data"] = state["data"].get(k, False)
    return state, k


def evict(state):
    k = state["pend"]
    state["pend"] = ""
    if k == "" or k not in state["map"]:
        if k != "":
            state["used"] -= state["pend_size"]
            state["n"] -= 1
        return state, 0
    size = state["map"].pop(k)
    data = state["data"].pop(k)
    state["lru"].remove(k)
    state["used"] -= size
    state["n"] -= 1
    if data:
        state["nd"] -= 1
    return state, size


def drop(state, key):
    if key not in state["map"]:
        return state, 0
    size = state["map"].pop(key)
    data = state["data"].pop(key)
    state["lru"].remove(key)
    state["used"] -= size
    state["n"] -= 1
    if data:
        state["nd"] -= 1
    return state, size


def used(state):
    return state["used"]


def count(state):
    return state["n"]


def data_count(state):
    return state["nd"]


def contents(state):
    return dict(state["map"])


def data_keys(state):
    return sorted(k for k, d in state["data"].items() if d)


def order(state):
    return list(state["lru"])


def pending(state):
    return state["pend"]

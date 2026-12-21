def start():
    return {"bench": 0, "ready": 0, "donated": 0, "reserved": 0, "tags": 0}


def visible(state):
    return [state[key] for key in ("bench", "ready", "donated", "reserved")]


def add(state):
    if state["bench"] + state["ready"] >= 3:
        return state, "has_space"
    state["bench"] += 1
    return state, "OK"


def tag(state):
    if state["bench"] <= state["tags"]:
        return state, "has_untagged"
    state["tags"] += 1
    return state, "OK"


def move(state):
    if state["tags"] == 0:
        return state, "has_tag"
    state["bench"] -= 1
    state["tags"] -= 1
    state["ready"] += 1
    return state, "OK"


def reserve(state):
    if state["ready"] <= state["reserved"]:
        return state, "has_free_ready"
    state["reserved"] += 1
    return state, "OK"


def donate(state):
    if state["reserved"] == 0:
        return state, "has_reservation"
    if state["donated"] >= 4:
        return state, "donation_room"
    state["ready"] -= 1
    state["reserved"] -= 1
    state["donated"] += 1
    return state, "OK"

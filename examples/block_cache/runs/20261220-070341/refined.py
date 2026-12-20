# 狀態：blocks 是 {鍵: (大小, 是不是資料區塊)}，插入順序就是由最久沒用到最近用過；
# pending 是選中的鍵，沒有選中時是 None（鍵可能是空字串，所以不用 "" 表示沒有）。


def start(capacity: int) -> dict:
    return {"capacity": capacity, "blocks": {}, "pending": None}


def _copy(state):
    return {**state, "blocks": dict(state["blocks"])}


def _take(s, key):
    return int(s["blocks"].pop(key)[0]) if key in s["blocks"] else 0


def put(state: dict, key: str, size: int, data: bool) -> tuple[dict, bool]:
    s = _copy(state)
    b = s["blocks"]
    if sum(v[0] for k, v in b.items() if k != key) + size > s["capacity"]:
        return s, False
    b.pop(key, None)
    b[key] = (size, bool(data))
    return s, True


def get(state: dict, key: str) -> tuple[dict, int]:
    s = _copy(state)
    b = s["blocks"]
    if key not in b:
        return s, 0
    b[key] = b.pop(key)
    return s, int(b[key][0])


def select(state: dict) -> tuple[dict, str]:
    s = _copy(state)
    s["pending"] = next(iter(s["blocks"]), None)
    return s, s["pending"] or ""


def evict(state: dict) -> tuple[dict, int]:
    s = _copy(state)
    key, s["pending"] = s["pending"], None
    return s, _take(s, key)


def drop(state: dict, key: str) -> tuple[dict, int]:
    s = _copy(state)
    return s, _take(s, key)


def used(state: dict) -> int:
    return int(sum(v[0] for v in state["blocks"].values()))


def count(state: dict) -> int:
    return len(state["blocks"])


def data_count(state: dict) -> int:
    return len(data_keys(state))


def contents(state: dict) -> dict[str, int]:
    return {k: int(v[0]) for k, v in sorted(state["blocks"].items())}


def data_keys(state: dict) -> list[str]:
    return sorted(k for k, v in state["blocks"].items() if v[1])


def order(state: dict) -> list[str]:
    return list(state["blocks"])


def pending(state: dict) -> str:
    return state["pending"] or ""

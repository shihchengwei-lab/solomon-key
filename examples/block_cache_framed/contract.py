"""區塊快取的大小帳：附框架的版本。

規則、範例和起始設定跟已封印的 examples/block_cache/contract.py 一樣；差別是區塊、順序、選中的鍵和帳都由下面的 FRAME 負責，
大小和個數每次從現有區塊現算，工匠只寫 fits（放不放得下）和 victim（挑誰淘汰）。

以下是原契約的說明：

來源：apache/hbase PR #8939（HBASE-30584，LruBlockCache／LruAdaptiveBlockCache）。這裡用自己的話把那段邏輯
縮成 Python 小模型，沒有照抄原始碼；驗的是這個縮版，不是 HBase 的 Java 程式。
真實的兩個錯：
1. 同一個鍵被換成新區塊時，加了新區塊的大小，卻沒扣掉被換掉的舊區塊，區塊數也多算一次。
2. 淘汰時先選中區塊 A，A 被同一個鍵的 B 換掉之後才真正移除：移除的是 B，扣掉的卻是 A 的大小。
真實程式裡第 2 個錯是兩條執行緒搶先後，這裡把「選中」和「移除」拆成兩個指令，順序由裁判排。
"""
from hypothesis import strategies as st

KIND = "machine"
NAME = "block_cache"
SIGNATURE = """
def start(capacity: int) -> dict
def put(state: dict, key: str, size: int, data: bool) -> tuple[dict, bool]
def get(state: dict, key: str) -> tuple[dict, int]
def select(state: dict) -> tuple[dict, str]
def evict(state: dict) -> tuple[dict, int]
def drop(state: dict, key: str) -> tuple[dict, int]
def used(state: dict) -> int
def count(state: dict) -> int
def data_count(state: dict) -> int
def contents(state: dict) -> dict[str, int]
def data_keys(state: dict) -> list[str]
def order(state: dict) -> list[str]
def pending(state: dict) -> str
"""
DESCRIPTION = (
    "一個有容量上限的區塊快取，每個鍵放一個區塊，區塊有大小，也標明是不是資料區塊。"
    "capacity 是容量上限。put 把區塊放進 key：快取裡其他區塊的大小加上這個區塊不超過容量時收下，回傳 True，"
    "同一個鍵原本有區塊就換掉；超過時不收，回傳 False，什麼都不變。收下的區塊變成最近用過的。"
    "get 取 key 的區塊，回傳它的大小並讓它變成最近用過的；沒有就回傳 0。"
    "select 選出最久沒用的那個鍵準備淘汰，回傳那個鍵，快取是空的就回傳空字串；選中不等於移除。"
    "evict 把選中的那個鍵現在放著的區塊移除，回傳移除的區塊大小；選中後那個鍵已經沒有區塊、或沒有選中任何鍵時回傳 0。"
    "drop 直接移除 key 的區塊（例如它所屬的檔案被刪了），回傳移除的大小，沒有就回傳 0；drop 不改選中的鍵。"
    "evict 之後就沒有選中的鍵。選中之後到 evict 之前，同一個鍵可能被 put 換成別的區塊，也可能被 drop 移除。"
    "used 查快取記的總大小，count 查區塊數，data_count 查資料區塊數，contents 查每個鍵現在放的區塊大小，"
    "data_keys 查放資料區塊的鍵（由小到大排序），order 查所有鍵從最久沒用到最近用過的順序，pending 查選中的鍵（沒有就是空字串）。"
)

KEYS = ["a", "b", "c"]
INIT = {"capacity": st.integers(min_value=5, max_value=40)}
COMMANDS = {
    "put": {"key": st.sampled_from(KEYS), "size": st.integers(min_value=1, max_value=12), "data": st.booleans()},
    "get": {"key": st.sampled_from(KEYS)},
    "select": {},
    "evict": {},
    "drop": {"key": st.sampled_from(KEYS)},
}
QUERIES = ["used", "count", "data_count", "contents", "data_keys", "order", "pending"]
ALLOWED_ERRORS = {}
MAX_STEPS = 20


def _same_except(before, after, fields):
    return all(before[f] == after[f] for f in before if f not in fields)


def put_ok(s):
    if s["op"] != "put":
        return True
    k, size, data = s["args"]["key"], s["args"]["size"], s["args"]["data"]
    b, a = s["before"], s["after"]
    others = sum(v for kk, v in b["contents"].items() if kk != k)
    if others + size > s["init"]["capacity"]:
        return s["result"] is False and a == b
    want_contents = dict(b["contents"], **{k: size})
    want_data = sorted((set(b["data_keys"]) - {k}) | ({k} if data else set()))
    want_order = [x for x in b["order"] if x != k] + [k]
    return (s["result"] is True and a["contents"] == want_contents and a["data_keys"] == want_data
            and a["order"] == want_order and a["pending"] == b["pending"])


def get_ok(s):
    if s["op"] != "get":
        return True
    k, b, a = s["args"]["key"], s["before"], s["after"]
    if k not in b["contents"]:
        return s["result"] == 0 and a == b
    return (s["result"] == b["contents"][k] and a["order"] == [x for x in b["order"] if x != k] + [k]
            and _same_except(b, a, {"order"}))


def select_ok(s):
    if s["op"] != "select":
        return True
    b, a = s["before"], s["after"]
    want = b["order"][0] if b["order"] else ""
    return s["result"] == want and a["pending"] == want and _same_except(b, a, {"pending"})


def evict_ok(s):
    if s["op"] != "evict":
        return True
    b, a = s["before"], s["after"]
    k = b["pending"]
    if k == "" or k not in b["contents"]:
        return s["result"] == 0 and a == dict(b, pending="")
    want_contents = {x: v for x, v in b["contents"].items() if x != k}
    return (s["result"] == b["contents"][k] and a["contents"] == want_contents
            and a["data_keys"] == [x for x in b["data_keys"] if x != k]
            and a["order"] == [x for x in b["order"] if x != k] and a["pending"] == "")


def drop_ok(s):
    if s["op"] != "drop":
        return True
    k, b, a = s["args"]["key"], s["before"], s["after"]
    if k not in b["contents"]:
        return s["result"] == 0 and a == b
    return (s["result"] == b["contents"][k]
            and a["contents"] == {x: v for x, v in b["contents"].items() if x != k}
            and a["data_keys"] == [x for x in b["data_keys"] if x != k]
            and a["order"] == [x for x in b["order"] if x != k] and a["pending"] == b["pending"])


def books_ok(s):
    a = s["after"]
    return (a["used"] == sum(a["contents"].values()) and a["count"] == len(a["contents"])
            and a["data_count"] == len(a["data_keys"]) and set(a["data_keys"]) <= set(a["contents"])
            and sorted(a["order"]) == sorted(a["contents"]) and len(a["order"]) == len(a["contents"]))


EMPTY = {"used": 0, "count": 0, "data_count": 0, "contents": {}, "data_keys": [], "order": [], "pending": ""}

RULES = [
    {"id": "R1", "scope": "trace", "text": "一開始快取是空的，沒有選中的鍵",
     "check": lambda init, start, steps: start == EMPTY},
    {"id": "R2", "text": "放入：其他區塊加上這個區塊不超過容量時收下、回傳 True，那個鍵放的就是這個區塊（大小、是不是資料區塊都照新的），"
                         "它變成最近用過的，選中的鍵不變；超過容量時回傳 False，什麼都不變",
     "check": put_ok},
    {"id": "R3", "text": "取用：有區塊就回傳它的大小、讓它變成最近用過的，其他都不變；沒有就回傳 0，什麼都不變",
     "check": get_ok},
    {"id": "R4", "text": "選中：回傳最久沒用的鍵（空的就回傳空字串），把它記成選中的鍵，其他都不變",
     "check": select_ok},
    {"id": "R5", "text": "淘汰：移除選中的鍵現在放著的區塊，回傳這個區塊的大小，之後沒有選中的鍵；"
                         "選中的鍵已經沒有區塊或沒有選中時回傳 0，只清掉選中的鍵",
     "check": evict_ok},
    {"id": "R6", "text": "帳要對：做完每一步，記的總大小等於所有區塊大小加起來，區塊數等於區塊個數，資料區塊數等於資料區塊個數，"
                         "順序裡剛好是每個有區塊的鍵各一次",
     "check": books_ok},
    {"id": "R7", "text": "直接移除：有區塊就移除、回傳它的大小，選中的鍵不變；沒有就回傳 0，什麼都不變",
     "check": drop_ok},
]

EXAMPLES = [
    {"init": {"capacity": 20},
     "start": EMPTY,
     "steps": [
         ("put", {"key": "a", "size": 4, "data": True}, True,
          {"used": 4, "count": 1, "data_count": 1, "contents": {"a": 4}, "data_keys": ["a"], "order": ["a"], "pending": ""}),
         ("put", {"key": "b", "size": 6, "data": False}, True,
          {"used": 10, "count": 2, "data_count": 1, "contents": {"a": 4, "b": 6}, "data_keys": ["a"], "order": ["a", "b"], "pending": ""}),
         ("put", {"key": "a", "size": 9, "data": True}, True,
          {"used": 15, "count": 2, "data_count": 1, "contents": {"a": 9, "b": 6}, "data_keys": ["a"], "order": ["b", "a"], "pending": ""}),
         ("put", {"key": "c", "size": 8, "data": False}, False,
          {"used": 15, "count": 2, "data_count": 1, "contents": {"a": 9, "b": 6}, "data_keys": ["a"], "order": ["b", "a"], "pending": ""}),
         ("select", {}, "b",
          {"used": 15, "count": 2, "data_count": 1, "contents": {"a": 9, "b": 6}, "data_keys": ["a"], "order": ["b", "a"], "pending": "b"}),
         ("put", {"key": "b", "size": 10, "data": True}, True,
          {"used": 19, "count": 2, "data_count": 2, "contents": {"a": 9, "b": 10}, "data_keys": ["a", "b"], "order": ["a", "b"], "pending": "b"}),
         ("evict", {}, 10,
          {"used": 9, "count": 1, "data_count": 1, "contents": {"a": 9}, "data_keys": ["a"], "order": ["a"], "pending": ""}),
         ("get", {"key": "b"}, 0,
          {"used": 9, "count": 1, "data_count": 1, "contents": {"a": 9}, "data_keys": ["a"], "order": ["a"], "pending": ""}),
         ("select", {}, "a",
          {"used": 9, "count": 1, "data_count": 1, "contents": {"a": 9}, "data_keys": ["a"], "order": ["a"], "pending": "a"}),
         ("evict", {}, 9, EMPTY),
         ("evict", {}, 0, EMPTY),
     ]},
    {"init": {"capacity": 10},
     "start": EMPTY,
     "steps": [
         ("put", {"key": "c", "size": 3, "data": False}, True,
          {"used": 3, "count": 1, "data_count": 0, "contents": {"c": 3}, "data_keys": [], "order": ["c"], "pending": ""}),
         ("select", {}, "c",
          {"used": 3, "count": 1, "data_count": 0, "contents": {"c": 3}, "data_keys": [], "order": ["c"], "pending": "c"}),
         ("drop", {"key": "c"}, 3, dict(EMPTY, pending="c")),
         ("evict", {}, 0, EMPTY),
     ]},
]


# ---------- 框架（跟契約一起封印；工匠看得到說明，改不到程式）----------
HOOKS = """
def fits(others: int, size: int, capacity: int) -> bool
def victim(order: list[str]) -> str
"""
HOOK_DESCRIPTION = (
    'fits：快取裡其他區塊加起來是 others，新區塊大小是 size，容量是 capacity，回傳收不收得下。victim：order 是所有鍵從最久沒用到最近用過的順序（不是空的），回傳要淘汰的鍵。'
)
FRAME_TEXT = [
    '區塊、使用順序、選中的鍵都由框架記；大小、個數、資料區塊數每次都從現有區塊現算，不另外記帳',
    '放入時框架算好其他區塊的總大小，問 fits 收不收；收下就整個換掉那個鍵的區塊，並移到最近用過',
    '取用命中時移到最近用過；選中時把順序交給 victim 挑；淘汰和直接移除都移除那個鍵現在的區塊、回傳它的大小',
]
FRAME = """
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
"""

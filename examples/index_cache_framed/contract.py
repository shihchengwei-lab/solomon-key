"""遠端索引快取的開關帳：附框架的版本（草稿，未封印）。

規則、範例和起始設定跟已封印的 examples/index_cache/contract.py 一樣；差別是階段、刪除工作、開關帳都由下面的 FRAME 負責，
開著的索引永遠等於快取裡的加上等刪除的，工匠只寫 over_capacity 和 victim。

以下是原契約的說明：

來源：apache/kafka PR #24292（KAFKA-21569，RemoteIndexCache）。這裡用自己的話把那段邏輯縮成 Python 小模型，
沒有照抄原始碼；驗的是這個縮版，不是 Kafka 的 Java 程式。
快取放的是遠端日誌段的索引，每個條目開著一份索引檔。條目被淘汰時，索引檔改名成待刪，排一個延後刪除的工作；
那個工作跑的時候才關掉索引、刪掉檔案。真實的兩個錯：
1. 清理器在還原（啟動時把舊條目載回快取）之後才啟動：還原途中被淘汰的條目，檔案改了名卻沒有排刪除工作。
2. 還原途中淘汰了一個條目，接著還原下一段失敗：關機會取消排好的刪除工作，而失敗處理只關快取裡還在的條目，
   那個被淘汰的條目沒人關，索引一直開著。關機（close）也有同樣的缺口。
"""
from hypothesis import strategies as st

KIND = "machine"
NAME = "index_cache"
SIGNATURE = """
def start(capacity: int) -> dict
def restore(state: dict, key: str, ok: bool) -> tuple[dict, None]
def finish_init(state: dict) -> tuple[dict, None]
def get(state: dict, key: str) -> tuple[dict, bool]
def tick(state: dict) -> tuple[dict, int]
def close(state: dict) -> tuple[dict, None]
def phase(state: dict) -> str
def cached(state: dict) -> list[str]
def pending(state: dict) -> list[str]
def open_handles(state: dict) -> list[str]
def deleted_files(state: dict) -> list[str]
"""
DESCRIPTION = (
    "一個最多放 capacity 個條目的索引快取，每個條目是一個鍵，載入時開一份索引。"
    "快取有四個階段：start 之後是 init（啟動中），finish_init 之後是 running，還原失敗是 failed，close 之後是 closed。"
    "restore 只能在 init 用：ok 為 True 時把 key 載入快取（已經在快取裡就只把它移到最近用過，不另開索引）；"
    "ok 為 False 表示還原這一段失敗，快取停下來，階段變成 failed。在其他階段 restore 丟出 ValueError，什麼都不變。"
    "finish_init 只能在 init 用，把階段變成 running；其他階段丟出 ValueError。"
    "get 只能在 running 用：key 在快取裡就移到最近用過、回傳 True；不在就載入並回傳 False。其他階段丟出 ValueError。"
    "載入使條目超過 capacity 時，淘汰最久沒用的條目：它離開快取，索引檔改名成待刪，排一個延後刪除的工作，"
    "工作跑之前它的索引還開著。tick 是清理器跑一輪：在 init 或 running 時，把所有排好的刪除工作做完"
    "（關掉索引、刪掉待刪檔），回傳做了幾個；在 failed 或 closed 時什麼都不做，回傳 0。"
    "還原失敗和 close 都會停掉清理器、取消所有排好的刪除工作，而且要把快取裡的條目和等著刪除的條目全部關掉，"
    "待刪檔留在磁碟上等下次啟動再清。close 在 init 或 running 時把階段變成 closed，在 failed 或 closed 時什麼都不做。"
    "phase 查階段；cached 查快取裡的鍵，從最久沒用到最近用過；pending 查排了刪除工作、還沒跑的鍵（由小到大）；"
    "open_handles 查開著的索引屬於哪些鍵（由小到大，同一個鍵開了兩份就列兩次）；deleted_files 查磁碟上的待刪檔屬於哪些鍵（由小到大）。"
)

KEYS = ["a", "b", "c", "d"]
INIT = {"capacity": st.integers(min_value=1, max_value=3)}
COMMANDS = {
    "restore": {"key": st.sampled_from(KEYS), "ok": st.sampled_from([True, True, True, False])},
    "finish_init": {},
    "get": {"key": st.sampled_from(KEYS)},
    "tick": {},
    "close": {},
}
QUERIES = ["phase", "cached", "pending", "open_handles", "deleted_files"]
ALLOWED_ERRORS = {"restore": ["ValueError"], "finish_init": ["ValueError"], "get": ["ValueError"]}
MAX_STEPS = 20


def _load(before, key, capacity):
    """載入 key 之後應該看到的 cached、pending、deleted_files。"""
    cached = [k for k in before["cached"] if k != key] + [key]
    pending, files = list(before["pending"]), list(before["deleted_files"])
    while len(cached) > capacity:
        out = cached.pop(0)
        pending.append(out)
        files.append(out)
    return cached, sorted(pending), sorted(files)


def _unchanged_error(s):
    return s["error"] == "ValueError" and s["after"] == s["before"]


def restore_ok(s):
    if s["op"] != "restore":
        return True
    b, a = s["before"], s["after"]
    if b["phase"] != "init":
        return _unchanged_error(s)
    if not s["args"]["ok"]:
        return (s["error"] is None and a["phase"] == "failed" and a["cached"] == [] and a["pending"] == []
                and a["deleted_files"] == b["deleted_files"])
    cached, pending, files = _load(b, s["args"]["key"], s["init"]["capacity"])
    return (s["error"] is None and a["phase"] == "init" and a["cached"] == cached and a["pending"] == pending
            and a["deleted_files"] == files)


def finish_ok(s):
    if s["op"] != "finish_init":
        return True
    b, a = s["before"], s["after"]
    if b["phase"] != "init":
        return _unchanged_error(s)
    return s["error"] is None and a == dict(b, phase="running")


def get_ok(s):
    if s["op"] != "get":
        return True
    b, a = s["before"], s["after"]
    if b["phase"] != "running":
        return _unchanged_error(s)
    k = s["args"]["key"]
    cached, pending, files = _load(b, k, s["init"]["capacity"])
    return (s["error"] is None and s["result"] == (k in b["cached"]) and a["phase"] == "running"
            and a["cached"] == cached and a["pending"] == pending and a["deleted_files"] == files)


def tick_ok(s):
    if s["op"] != "tick":
        return True
    b, a = s["before"], s["after"]
    if b["phase"] not in ("init", "running"):
        return s["error"] is None and s["result"] == 0 and a == b
    files = list(b["deleted_files"])
    for k in b["pending"]:
        files.remove(k)
    return (s["error"] is None and s["result"] == len(b["pending"]) and a["pending"] == []
            and a["cached"] == b["cached"] and a["phase"] == b["phase"] and a["deleted_files"] == files)


def close_ok(s):
    if s["op"] != "close":
        return True
    b, a = s["before"], s["after"]
    if b["phase"] not in ("init", "running"):
        return s["error"] is None and a == b
    return (s["error"] is None and a["phase"] == "closed" and a["cached"] == [] and a["pending"] == []
            and a["deleted_files"] == b["deleted_files"])


def books_ok(s):
    a = s["after"]
    live = a["phase"] in ("init", "running")
    return (a["open_handles"] == sorted(a["cached"] + a["pending"])
            and len(set(a["cached"])) == len(a["cached"])
            and (not live or a["deleted_files"] == a["pending"]))


EMPTY = {"phase": "init", "cached": [], "pending": [], "open_handles": [], "deleted_files": []}

RULES = [
    {"id": "R1", "scope": "trace", "text": "一開始在 init，快取、等刪除的、開著的索引、待刪檔都是空的",
     "check": lambda init, start, steps: start == EMPTY},
    {"id": "R2", "text": "還原：只能在 init。成功就把鍵載入（已在快取就移到最近用過），超過容量就淘汰最久沒用的，"
                         "被淘汰的排刪除工作、檔案改名待刪；失敗就變成 failed，快取和等刪除的清空，待刪檔留著。"
                         "其他階段丟出 ValueError，什麼都不變",
     "check": restore_ok},
    {"id": "R3", "text": "結束啟動：只能在 init，變成 running，其他都不變；其他階段丟出 ValueError，什麼都不變",
     "check": finish_ok},
    {"id": "R4", "text": "取用：只能在 running。在快取裡就移到最近用過、回傳 True；不在就載入（照樣可能淘汰）、回傳 False。"
                         "其他階段丟出 ValueError，什麼都不變",
     "check": get_ok},
    {"id": "R5", "text": "清理器跑一輪：在 init 或 running 時做完所有排好的刪除工作，回傳做了幾個，那些待刪檔刪掉、快取不變；"
                         "在 failed 或 closed 時什麼都不做，回傳 0",
     "check": tick_ok},
    {"id": "R6", "text": "關機：在 init 或 running 時變成 closed，快取和等刪除的清空，待刪檔留著；在 failed 或 closed 時什麼都不做",
     "check": close_ok},
    {"id": "R7", "text": "開關帳要對：做完每一步，開著的索引剛好是快取裡的條目加上等著刪除的條目，一個不多一個不少"
                         "（所以 failed 和 closed 之後沒有開著的索引）；快取裡同一個鍵只有一個；"
                         "還在 init 或 running 時，每個待刪檔都有排好的刪除工作",
     "check": books_ok},
]

EXAMPLES = [
    {"init": {"capacity": 1},
     "start": EMPTY,
     "steps": [
         ("restore", {"key": "a", "ok": True}, None,
          {"phase": "init", "cached": ["a"], "pending": [], "open_handles": ["a"], "deleted_files": []}),
         ("restore", {"key": "b", "ok": True}, None,
          {"phase": "init", "cached": ["b"], "pending": ["a"], "open_handles": ["a", "b"], "deleted_files": ["a"]}),
         ("restore", {"key": "c", "ok": False}, None,
          {"phase": "failed", "cached": [], "pending": [], "open_handles": [], "deleted_files": ["a"]}),
         ("tick", {}, 0,
          {"phase": "failed", "cached": [], "pending": [], "open_handles": [], "deleted_files": ["a"]}),
         ("get", {"key": "a"}, {"raises": "ValueError"},
          {"phase": "failed", "cached": [], "pending": [], "open_handles": [], "deleted_files": ["a"]}),
         ("close", {}, None,
          {"phase": "failed", "cached": [], "pending": [], "open_handles": [], "deleted_files": ["a"]}),
     ]},
    {"init": {"capacity": 2},
     "start": EMPTY,
     "steps": [
         ("restore", {"key": "a", "ok": True}, None,
          {"phase": "init", "cached": ["a"], "pending": [], "open_handles": ["a"], "deleted_files": []}),
         ("finish_init", {}, None,
          {"phase": "running", "cached": ["a"], "pending": [], "open_handles": ["a"], "deleted_files": []}),
         ("get", {"key": "b"}, False,
          {"phase": "running", "cached": ["a", "b"], "pending": [], "open_handles": ["a", "b"], "deleted_files": []}),
         ("get", {"key": "a"}, True,
          {"phase": "running", "cached": ["b", "a"], "pending": [], "open_handles": ["a", "b"], "deleted_files": []}),
         ("get", {"key": "c"}, False,
          {"phase": "running", "cached": ["a", "c"], "pending": ["b"], "open_handles": ["a", "b", "c"], "deleted_files": ["b"]}),
         ("get", {"key": "b"}, False,
          {"phase": "running", "cached": ["c", "b"], "pending": ["a", "b"], "open_handles": ["a", "b", "b", "c"], "deleted_files": ["a", "b"]}),
         ("tick", {}, 2,
          {"phase": "running", "cached": ["c", "b"], "pending": [], "open_handles": ["b", "c"], "deleted_files": []}),
         ("get", {"key": "d"}, False,
          {"phase": "running", "cached": ["b", "d"], "pending": ["c"], "open_handles": ["b", "c", "d"], "deleted_files": ["c"]}),
         ("close", {}, None,
          {"phase": "closed", "cached": [], "pending": [], "open_handles": [], "deleted_files": ["c"]}),
         ("restore", {"key": "a", "ok": True}, {"raises": "ValueError"},
          {"phase": "closed", "cached": [], "pending": [], "open_handles": [], "deleted_files": ["c"]}),
     ]},
]


# ---------- 框架（跟契約一起封印；工匠看得到說明，改不到程式）----------
HOOKS = """
def over_capacity(count: int, capacity: int) -> bool
def victim(order: list[str]) -> str
"""
HOOK_DESCRIPTION = (
    'over_capacity：快取裡有 count 個條目、容量是 capacity，回傳是不是超過容量、要再淘汰一個。victim：order 是快取裡的鍵，從最久沒用到最近用過（不是空的），回傳要淘汰的鍵。'
)
FRAME_TEXT = [
    '階段、快取順序、排好的刪除工作、待刪檔都由框架記；開著的索引不另外記，永遠等於快取裡的加上等刪除的',
    '載入時框架問 over_capacity 要不要淘汰，要就請 victim 挑一個；被挑中的離開快取、排刪除工作、檔案改名待刪',
    '清理器、還原失敗、關機、各階段能做什麼都由框架負責：失敗和關機一律清空快取和刪除工作，待刪檔留著',
]
FRAME = """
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
"""

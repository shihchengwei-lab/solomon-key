# 召喚報告：index_cache

- AI 來源：信箱模式（題目寫到 index_cache/，由外部 AI 回答）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 一開始在 init，快取、等刪除的、開著的索引、待刪檔都是空的
- R2 還原：只能在 init。成功就把鍵載入（已在快取就移到最近用過），超過容量就淘汰最久沒用的，被淘汰的排刪除工作、檔案改名待刪；失敗就變成 failed，快取和等刪除的清空，待刪檔留著。其他階段丟出 ValueError，什麼都不變
- R3 結束啟動：只能在 init，變成 running，其他都不變；其他階段丟出 ValueError，什麼都不變
- R4 取用：只能在 running。在快取裡就移到最近用過、回傳 True；不在就載入（照樣可能淘汰）、回傳 False。其他階段丟出 ValueError，什麼都不變
- R5 清理器跑一輪：在 init 或 running 時做完所有排好的刪除工作，回傳做了幾個，那些待刪檔刪掉、快取不變；在 failed 或 closed 時什麼都不做，回傳 0
- R6 關機：在 init 或 running 時變成 closed，快取和等刪除的清空，待刪檔留著；在 failed 或 closed 時什麼都不做
- R7 開關帳要對：做完每一步，開著的索引剛好是快取裡的條目加上等著刪除的條目，一個不多一個不少（所以 failed 和 closed 之後沒有開著的索引）；快取裡同一個鍵只有一個；還在 init 或 running 時，每個待刪檔都有排好的刪除工作

## 每次嘗試

### 第 1 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 不用 AI 的精煉器

- 大小 616 → 611，採用
- 重審：通過

## 精煉

- 大小 611 → 546，採用精煉版

## 最終程式碼

```python
def _copy(state):
    return {k: list(v) if isinstance(v, list) else v for k, v in state.items()}


def start(capacity: int) -> dict:
    return {"phase": "init", "capacity": capacity,
            "cache": [], "pending": [], "handles": [], "deleted": []}


def _load(s, key):
    """Load key into the cache; return True if it was already cached."""
    hit = key in s["cache"]
    if hit:
        s["cache"].remove(key)
    else:
        s["handles"].append(key)
    s["cache"].append(key)
    while len(s["cache"]) > s["capacity"]:
        victim = s["cache"].pop(0)
        s["pending"].append(victim)
        s["deleted"].append(victim)
    return hit


def _shutdown(s, new_phase):
    s.update(phase=new_phase, cache=[], pending=[], handles=[])


def _require(state, phase_name, op):
    if state["phase"] != phase_name:
        raise ValueError(f"{op} only allowed in {phase_name}")
    return _copy(state)


def restore(state: dict, key: str, ok: bool) -> tuple:
    s = _require(state, "init", "restore")
    if ok:
        _load(s, key)
    else:
        _shutdown(s, "failed")
    return s, None


def finish_init(state: dict) -> tuple:
    s = _require(state, "init", "finish_init")
    s["phase"] = "running"
    return s, None


def get(state: dict, key: str) -> tuple:
    s = _require(state, "running", "get")
    return s, _load(s, key)


def tick(state: dict) -> tuple:
    s = _copy(state)
    if s["phase"] not in ("init", "running"):
        return s, 0
    for key in s["pending"]:
        for bucket in (s["handles"], s["deleted"]):
            if key in bucket:
                bucket.remove(key)
    count = len(s["pending"])
    s["pending"] = []
    return s, count


def close(state: dict) -> tuple:
    s = _copy(state)
    if s["phase"] in ("init", "running"):
        _shutdown(s, "closed")
    return s, None


def phase(state: dict) -> str:
    return state["phase"]


def cached(state: dict) -> list:
    return list(state["cache"])


def pending(state: dict) -> list:
    return sorted(state["pending"])


def open_handles(state: dict) -> list:
    return sorted(state["handles"])


def deleted_files(state: dict) -> list:
    return sorted(state["deleted"])
```

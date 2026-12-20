# 召喚報告：block_cache

- AI 來源：信箱模式（題目寫到 block_cache/，由外部 AI 回答）
- 嘗試次數：2
- 結果：通過

## 契約規則

- R1 一開始快取是空的，沒有選中的鍵
- R2 放入：其他區塊加上這個區塊不超過容量時收下、回傳 True，那個鍵放的就是這個區塊（大小、是不是資料區塊都照新的），它變成最近用過的，選中的鍵不變；超過容量時回傳 False，什麼都不變
- R3 取用：有區塊就回傳它的大小、讓它變成最近用過的，其他都不變；沒有就回傳 0，什麼都不變
- R4 選中：回傳最久沒用的鍵（空的就回傳空字串），把它記成選中的鍵，其他都不變
- R5 淘汰：移除選中的鍵現在放著的區塊，回傳這個區塊的大小，之後沒有選中的鍵；選中的鍵已經沒有區塊或沒有選中時回傳 0，只清掉選中的鍵
- R6 帳要對：做完每一步，記的總大小等於所有區塊大小加起來，區塊數等於區塊個數，資料區塊數等於資料區塊個數，順序裡剛好是每個有區塊的鍵各一次
- R7 直接移除：有區塊就移除、回傳它的大小，選中的鍵不變；沒有就回傳 0，什麼都不變

## 每次嘗試

### 第 1 次：不通過
- 規則 R4（選中：回傳最久沒用的鍵（空的就回傳空字串），把它記成選中的鍵，其他都不變）被打破：照 start(capacity=5) → put(key='a', size=1, data=False) → select() → drop(key='a') → select() 做，結果是 start 之後 {'used': 0, 'count': 0, 'data_count': 0, 'contents': {}, 'data_keys': [], 'order': [], 'pending': ''}；第 1 步 put(key='a', size=1, data=False) 回傳 True，之後 {'used': 1, 'count': 1, 'data_count': 0, 'contents': {'a': 1}, 'data_keys': [], 'order': ['a'], 'pending': ''}；第 2 步 select() 回傳 'a'，之後 {'used': 1, 'count': 1, 'data_count': 0, 'contents': {'a': 1}, 'data_keys': [], 'order': ['a'], 'pending': 'a'}；第 3 步 drop(key='a') 回傳 1，之後 {'used': 0, 'count': 0, 'data_count': 0, 'contents': {}, 'data_keys': [], 'order': [], 'pending': 'a'}；第 4 步 select() 回傳 ''，之後 {'used': 0, 'count': 0, 'data_count': 0, 'contents': {}, 'data_keys': [], 'order': [], 'pending': 'a'}

### 第 2 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- R4：輸入 {'init': {'capacity': 5}, 'ops': [['put', {'key': 'a', 'size': 1, 'data': False}], ['select', {}], ['drop', {'key': 'a'}], ['select', {}]]}

## 精煉

- 大小 827 → 586，採用精煉版

## 最終程式碼

```python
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
```

你是工匠馬巴斯。請用 Python 寫出下面這個函式的實作。

函式簽名：def plan_deck(task: dict, seed: int) -> list[str]
用途：巴欽的出題器。task 是一張狀態表：task['alphabet'] 是事件字元（一定含有 '.'，'.' 代表什麼都不做，原地不動），task['model'] 有 'start'（起始狀態名）、'edges'（edges[狀態][事件] = 下一個狀態）、'observe'（observe[狀態] = 這個狀態看起來的樣子，字串）。seed 是整數。要回傳一份題單：14 條字串，每條剛好 12 個字元，只能用 alphabet 裡的字元。之後會有人照這張狀態表另外寫程式，可能寫錯幾個轉移；題單的用途是：照每條字串一步一步走，記下每一步看到的樣子，只要某條字串在正確版和錯誤版看到的樣子不一樣，就算抓到那個錯。目標是同一份題單能抓到越多種錯越好。同樣的 task 和 seed 要回傳同樣的題單。
必須遵守的規則：
  R1. 回傳 14 條字串，每條剛好 12 個字元
  R2. 只能用 alphabet 裡的字元
  R3. 走過的（狀態、事件）組合，不能比同一個 seed 的隨機題單少
範例（輸入 → 正確輸出）：
另外還有一個固定題庫評分（你看不到題目）：
  固定題庫：兩場出題器比賽的八題（每題三個種子，共 114 個錯要抓，公開），要抓到至少 83 個（現行巴欽抓到 82 個，隨機題單 69 個），不能把改名的正確版本當成錯，同樣輸入兩次要排出同樣的題單。另外四題保留題只記分。

只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用這些內建功能：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。任何名稱或屬性都不准含有連續兩個底線（例如 __name__、__class__），也不准用 global / nonlocal。

只回傳一個 ```python 程式碼區塊，不要解釋。

改良模式：下面是目前已經在用、通過過檢查的版本。請在它的基礎上加強，保留它原本做得到的事，再補上它做不到的；不要整個重寫成別的東西。
```python
"""巴欽第 0 代：從出題器比賽收服來的原版，包成契約要的 plan_deck。用來當 AI 改寫的底稿。"""
from collections import Counter
from itertools import product
from random import Random

WIDTH = 12   # 每條題目的步數
SLOTS = 14   # 一份題單的題目數


def trace_features(start, step, observe, recipe):
    """走一遍題目，記下看得到的轉移（前、事件、後），以及連續兩步、三步的組合。"""
    features = (set(), set(), set())
    state = start
    history = []
    for event in recipe:
        before = observe(state)
        state = step(state, event)
        after = observe(state)
        if event == ".":
            continue
        edge = (before, event, after)
        features[0].add(edge)
        history.append(edge)
        if len(history) >= 2:
            features[1].add(tuple(history[-2:]))
        if len(history) >= 3:
            features[2].add(tuple(history[-3:]))
    return features


def recipes(start, alphabet, step):
    """候選題目：走到每個狀態的最短路，後面接上所有三步的事件組合。"""
    alphabet = tuple(c for c in alphabet if c != ".")
    frontier = [(start, "")]
    seen = {start}
    pool = set()
    for state, prefix in frontier:
        for suffix in product(alphabet, repeat=3):
            pool.add((prefix + "".join(suffix)).ljust(WIDTH, "."))
        if len(prefix) == WIDTH - 3:
            continue
        for event in alphabet:
            nxt = step(state, event)
            if nxt not in seen:
                seen.add(nxt)
                frontier.append((nxt, prefix + event))
    return sorted(pool)


def feature_matrix(start, alphabet, step, observe, incumbent):
    return {r: trace_features(start, step, observe, r)
            for r in sorted(set(recipes(start, alphabet, step)) | set(incumbent))}


def improve(matrix, incumbent, profile=(1, 0)):
    """每一輪換掉一格題目，換成能多覆蓋最多新轉移的候選；最多換一半的格子。"""
    depth, preserve = profile
    current = list(incumbent)
    rounds = []
    for _ in range(SLOTS // 2):
        counts = [Counter(x for r in current for x in matrix[r][k]) for k in range(depth)]
        unique = [(slot, [set(x for x in matrix[old][k] if counts[k][x] == 1) for k in range(depth)])
                  for slot, old in enumerate(current)]
        proposal = None
        best = (0,) * depth
        used = set(current)
        for candidate, fs in matrix.items():
            if candidate in used:
                continue
            gains = [len(fs[k] - counts[k].keys()) for k in range(depth)]
            for slot, losses in unique:
                if preserve and losses[0] - fs[0]:
                    continue
                delta = tuple(gains[k] - len(losses[k] - fs[k]) for k in reversed(range(depth)))
                if delta > best:
                    best, proposal = delta, (slot, candidate)
        if proposal is None:
            break
        slot, recipe = proposal
        current[slot] = recipe
        rounds.append({"slot": slot, "recipe": recipe, "net_added": best})
    return tuple(current), rounds


def random_deck(alphabet, seed):
    """起手的隨機題單：SLOTS 條，每條 WIDTH 步。"""
    rng = Random(seed)
    return tuple("".join(rng.choices(alphabet, k=WIDTH)) for _ in range(SLOTS))


def plan(start, alphabet, step, seed):
    """巴欽的題單：從隨機題單出發，照狀態表換掉一部分，讓題單走過更多轉移。"""
    deck, _ = improve(feature_matrix(start, alphabet, step, lambda s: s, random_deck(alphabet, seed)),
                      random_deck(alphabet, seed))
    return list(deck)


def plan_deck(task, seed):
    model = task["model"]
    edges = model["edges"]
    return plan(model["start"], task["alphabet"], lambda s, e: edges[s][e], seed)
```
"""巴欽（#18 Bathin）：照狀態表規劃題單。

《所羅門的小鑰匙》說巴欽「能把人瞬間從一個國度帶到另一個國度」。
在這裡，國度就是狀態機裡的狀態：巴欽讀契約給的狀態表，排出一份題單，
讓照錯表寫出來的版本在某一步露出馬腳。

不用 AI，同樣的狀態表和種子永遠得到同樣的題單。

第 0 代是從出題器比賽的勝方收服來的（經過見 docs/HISTORY.md 第十二輪），
留在 goetia/hunters/archive/bathin_v0.py。現在用的是 AI 在封印契約
examples/bathin/contract.py 底下改寫的第 1 代（第十三輪）。
"""
from goetia.hunters import bathin_v1

WIDTH = bathin_v1.WIDTH   # 每條題目的步數
SLOTS = bathin_v1.SLOTS   # 一份題單的題目數


def plan_task(task, seed):
    """task 是契約格式的狀態表：{"alphabet", "model": {"start", "edges", "observe"}}。"""
    return list(bathin_v1.plan_deck(task, seed))


def plan(start, alphabet, step, seed, observe=None):
    """從起始狀態和轉移函式攤開整張狀態表，再交給 plan_task。沒給 observe 時，狀態本身就是看得到的樣子。"""
    observe = observe or (lambda s: s)
    names, order, edges = {start: "s0"}, [start], {}
    for state in order:
        row = edges[names[state]] = {}
        for event in alphabet:
            nxt = step(state, event)
            if nxt not in names:
                names[nxt] = f"s{len(names)}"
                order.append(nxt)
            row[event] = names[nxt]
    shown = {names[s]: str(observe(s)) for s in order}
    return plan_task({"alphabet": alphabet, "model": {"start": "s0", "edges": edges, "observe": shown}}, seed)

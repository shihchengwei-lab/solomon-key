"""巴欽（#18 Bathin）：照狀態表規劃題單。

《所羅門的小鑰匙》說巴欽「能把人瞬間從一個國度帶到另一個國度」。
在這裡，國度就是狀態機裡的狀態：巴欽讀契約給的狀態表，先找出走到每個狀態的最短路，
再挑出能多走過幾條還沒走過的轉移的題目，換掉隨機題單裡的一部分。

不用 AI，同樣的狀態表和種子永遠得到同樣的題單。

這柱魔神是從出題器比賽的勝方收服來的，程式邏輯照原樣搬進來，只改了名字。經過見 docs/HISTORY.md 第十二輪。
"""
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

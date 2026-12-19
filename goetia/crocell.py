"""克羅賽（#49 Crocell）：量出每個錯最短要多長的輸入才看得出來。

《所羅門的小鑰匙》說克羅賽教授幾何學與各種文藝科學。這裡他替出題器的題庫丈量距離：
對每個錯誤版本，在「正確版 × 錯誤版」的組合上做廣度優先搜尋，
找出最短的一串事件，走完之後兩邊看到的樣子不一樣。這就是那個錯的「最短揭露長度」。

有了這把量尺，巴欽漏掉的錯可以分成有名字的幾種：
- 太深：最短揭露長度已經碰到題單每條的長度，只剩一條精確的路抓得到。
- 不穩：同一題換種子，有時抓到、有時漏掉，問題不在深度，在規劃方法。
- 全漏但不深：每個種子都漏，但只要幾步就看得出來。

不用 AI，只讀題庫和評分結果，不改契約也不改題庫。
"""
from collections import deque


def exposing_length(reference, variant, alphabet):
    """最短揭露長度；兩邊永遠看不出差別（例如改名的正確版）時回傳 None。"""
    queue = deque([(reference["start"], variant["start"], 0)])
    seen = set()
    while queue:
        a, b, depth = queue.popleft()
        if (a, b) in seen:
            continue
        seen.add((a, b))
        if reference["observe"][a] != variant["observe"][b]:
            return depth
        for event in alphabet:
            queue.append((reference["edges"][a][event], variant["edges"][b][event], depth + 1))
    return None


def family_lengths(data):
    """題庫裡每一題、每一種錯的最短揭露長度（同一種錯有好幾個版本時取最短的）。"""
    out = {}
    for group, g in data.items():
        for key, task in g["tasks"].items():
            for case in g["cases"][key]:
                if case["family"] is None:
                    continue
                n = exposing_length(task["model"], case["model"], task["alphabet"])
                k = (group, key, case["family"])
                if n is not None and (k not in out or n < out[k]):
                    out[k] = n
    return out


def label(data, details, width, deep_margin=1):
    """把評分結果裡漏掉的錯貼上標籤。details 是題庫評分的 {"組/題/種子": [抓到的錯]}。"""
    lengths = family_lengths(data)
    rows = []
    for (group, key, family), n in sorted(lengths.items()):
        seeds = data[group]["seeds"]
        hits = [family in details.get(f"{group}/{key}/{s}", []) for s in seeds]
        if all(hits):
            continue
        missed = [s for s, h in zip(seeds, hits) if not h]
        if n >= width - deep_margin:
            kind = "太深"
        elif any(hits):
            kind = "不穩"
        else:
            kind = "全漏但不深"
        rows.append({"group": group, "task": key, "family": family, "length": n,
                     "missed_seeds": missed, "seeds": len(seeds), "kind": kind})
    return rows


def lines(rows, width):
    if not rows:
        return ["沒有漏掉的錯。"]
    out = []
    for r in rows:
        out.append(f"{r['kind']}｜{r['group']}/{r['task']} 的「{r['family']}」：最短 {r['length']} 步看得出來"
                   f"（題單每條 {width} 步），{len(r['missed_seeds'])}/{r['seeds']} 個種子漏掉"
                   f"（{', '.join(str(s) for s in r['missed_seeds'])}）")
    kinds = {}
    for r in rows:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    out.append("合計：" + "、".join(f"{k} {v} 個" for k, v in kinds.items()))
    return out


def for_benchmark(mod, benchmark):
    """契約的題庫是狀態機題庫（像巴欽那份）時，回傳量尺的說明行；不是就回傳 None。"""
    import json
    bench = getattr(mod, "BENCH", None)
    details = (benchmark or {}).get("details")
    width = getattr(mod, "WIDTH", None)
    if bench is None or not details or width is None or not (bench / "tasks.json").exists():
        return None
    try:
        data = json.loads((bench / "tasks.json").read_text(encoding="utf-8"))
        return lines(label(data, details, width), width)
    except Exception:
        return None

"""巴欽第二份契約：照狀態表規劃題單（每題 6 個種子）。

規則和第一份一樣；題庫的題目和錯誤版本也一樣，只是每題的種子從 3 個加到 6 個，
換種子就漏掉的錯（克羅賽說的「不穩」）會被量得更清楚。

巴欽拿到一張狀態表（有哪些狀態、每個事件把狀態帶到哪裡、每個狀態看起來是什麼），
要排出 14 條、每條 12 步的事件序列。之後用這份題單去比對別人寫的版本，
哪一步看到的東西不一樣，就抓到一個錯。
裁判是固定題庫：兩場出題器比賽的八題（公開，當門檻）和另外寫的四題（保留，只記分）。
"""
import hashlib
import json
import os
from pathlib import Path
from random import Random

from hypothesis import strategies as st

_ROOT = Path(os.environ["SOLOMON_HOME"]) if os.environ.get("SOLOMON_HOME") else Path(__file__).resolve().parents[2]
BENCH = _ROOT / "examples" / "bathin2" / "bench"
TRIAL_TIMEOUT = 300

N, WIDTH = 14, 12


@st.composite
def _tasks(draw):
    alphabet = draw(st.sampled_from([".AB", ".ABC", ".ABCD"]))
    n = draw(st.integers(1, 6))
    names = [f"q{i}" for i in range(n)]
    edges = {}
    for s in names:
        row = {".": s}
        for e in alphabet[1:]:
            row[e] = draw(st.sampled_from(names))
        edges[s] = row
    observe = {s: draw(st.sampled_from(["a", "b", "c"])) for s in names}
    return {"alphabet": alphabet, "model": {"start": "q0", "edges": edges, "observe": observe}}


INPUTS = {"task": _tasks(), "seed": st.integers(0, 10 ** 6)}


def _random_deck(alphabet, seed):
    rng = Random(seed)
    return ["".join(rng.choices(alphabet, k=WIDTH)) for _ in range(N)]


def _covered(task, deck):
    edges, seen = task["model"]["edges"], set()
    for trace in deck:
        s = task["model"]["start"]
        for e in trace:
            if e != ".":
                seen.add((s, e))
            s = edges[s][e]
    return len(seen)


def _shape(task, deck):
    return (isinstance(deck, list) and len(deck) == N
            and all(isinstance(t, str) and len(t) == WIDTH for t in deck))


def _legal(task, deck):
    return _shape(task, deck) and all(not set(t) - set(task["alphabet"]) for t in deck)


NAME = "plan_deck"
SIGNATURE = "def plan_deck(task: dict, seed: int) -> list[str]"
DESCRIPTION = (
    "巴欽的出題器。task 是一張狀態表：task['alphabet'] 是事件字元（一定含有 '.'，'.' 代表什麼都不做，原地不動），"
    "task['model'] 有 'start'（起始狀態名）、'edges'（edges[狀態][事件] = 下一個狀態）、'observe'（observe[狀態] = 這個狀態看起來的樣子，字串）。"
    "seed 是整數。要回傳一份題單：14 條字串，每條剛好 12 個字元，只能用 alphabet 裡的字元。"
    "之後會有人照這張狀態表另外寫程式，可能寫錯幾個轉移；題單的用途是：照每條字串一步一步走，"
    "記下每一步看到的樣子，只要某條字串在正確版和錯誤版看到的樣子不一樣，就算抓到那個錯。"
    "目標是同一份題單能抓到越多種錯越好。同樣的 task 和 seed 要回傳同樣的題單。"
)

RULES = [
    {"id": "R1", "text": "回傳 14 條字串，每條剛好 12 個字元",
     "check": lambda i, o: _shape(i["task"], o)},
    {"id": "R2", "text": "只能用 alphabet 裡的字元",
     "check": lambda i, o: _legal(i["task"], o)},
    {"id": "R3", "text": "走過的（狀態、事件）組合，不能比同一個 seed 的隨機題單少",
     "check": lambda i, o: _legal(i["task"], o)
     and _covered(i["task"], o) >= _covered(i["task"], _random_deck(i["task"]["alphabet"], i["seed"]))},
]

EXAMPLES = []

MANIFEST = {
    "tasks.json": "d3920c981f521bc8f260047ce5fab6963bc40bd169e3bf739d236609c7b5b2d2",
    "tasks.py": "29e99e8711acfc5cc524445f0581db8b5eebb2a4e82ecd6775d3d2d81702aa8e",
}

GATE_MIN = 216

BENCHMARK_TEXT = ("固定題庫：兩場出題器比賽的八題，每題六個種子（共 228 個錯要抓，公開），"
                  "要抓到至少 216 個（現行巴欽抓到 215 個，隨機題單 132 個），不能把改名的正確版本當成錯，"
                  "同樣輸入兩次要排出同樣的題單。另外四題保留題、每題六個種子，只記分。")


def _observable(model, trace):
    s = model["start"]
    out = [model["observe"][s]]
    for e in trace:
        s = model["edges"][s][e]
        out.append(model["observe"][s])
    return out


def BENCHMARK(plan_deck):
    for name, h in MANIFEST.items():
        if hashlib.sha256((BENCH / name).read_bytes()).hexdigest() != h:
            return {"passed": False, "reasons": [f"題庫檔案 {name} 被改過"], "summary": "題庫遭竄改"}
    if sorted(p.name for p in BENCH.iterdir() if p.is_file()) != sorted(MANIFEST):
        return {"passed": False, "reasons": ["題庫檔案多了或少了"], "summary": "題庫遭竄改"}
    data = json.loads((BENCH / "tasks.json").read_text(encoding="utf-8"))
    reasons, score, details = [], {}, {}
    for group in ("match1", "match2", "heldout"):
        got = total = 0
        for key in sorted(data[group]["tasks"]):
            task = data[group]["tasks"][key]
            cases = data[group]["cases"][key]
            families = {c["family"] for c in cases if c["family"] is not None}
            for seed in data[group]["seeds"]:
                total += len(families)
                try:
                    a = plan_deck(json.loads(json.dumps(task)), seed)
                    b = plan_deck(json.loads(json.dumps(task)), seed)
                except Exception as e:
                    reasons.append(f"排題單時出錯 {type(e).__name__}")
                    continue
                if a != b:
                    reasons.append("同樣的題目和種子，兩次排出的題單不同")
                if not _legal(task, a):
                    reasons.append("題單格式不對（要 14 條、每條 12 個合法字元）")
                    continue
                ref = [_observable(task["model"], t) for t in a]
                found = [c for c in cases if any(_observable(c["model"], t) != r for t, r in zip(a, ref))]
                if any(c["family"] is None for c in found):
                    reasons.append("把正確版本當成錯的")
                hit = {c["family"] for c in found if c["family"] is not None}
                got += len(hit)
                details[f"{group}/{key}/{seed}"] = sorted(hit)
        score[group] = [got, total]
    gate = [score["match1"][0] + score["match2"][0], score["match1"][1] + score["match2"][1]]
    if not reasons and gate[0] < GATE_MIN:
        reasons.append(f"比賽題抓到 {gate[0]}/{gate[1]} 種錯，門檻是 {GATE_MIN}")
    reasons = sorted(set(reasons))
    summary = (f"比賽題抓到 {gate[0]}/{gate[1]}（門檻 {GATE_MIN}），"
               f"保留題抓到 {score['heldout'][0]}/{score['heldout'][1]}")
    return {"passed": not reasons, "reasons": reasons, "summary": summary, "details": details, "score": score}

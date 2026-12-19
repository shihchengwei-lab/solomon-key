"""扎岡第二份契約：題庫擴大（第一版全部保留，可縮短 24 段、陷阱 15 個、保留 12 段），門檻提高。

扎岡原本只會請 AI 把通過的版本改短，再重新受審。這份契約要的是一個不用 AI 的精煉器：
拿一段已經通過檢查的程式碼，做保證安全的刪減，讓它變短但行為完全不變。
裁判是固定題庫：24 段可以縮短的程式、15 個陷阱（看起來能刪、其實一刪就壞）、12 段保留題。
"""
import ast
import copy
import hashlib
import os
import signal
from pathlib import Path

from hypothesis import strategies as st

# 專案根目錄：試煉在暫存資料夾跑時由工具用環境變數 SOLOMON_HOME 告知；直接載入時用這個檔案的位置往上推。
_ROOT = Path(os.environ["SOLOMON_HOME"]) if os.environ.get("SOLOMON_HOME") else Path(__file__).resolve().parents[2]
BENCH = _ROOT / "examples" / "zagan" / "bench2" / "cases.py"
TRIAL_TIMEOUT = 600

MANIFEST = {"examples/zagan/bench2/cases.py": "de5da2f0667f396889f5212809d29c7fc8db2405f942edeeca454efa801033e1"}


def _cases():
    ns = {}
    exec(compile(BENCH.read_text(encoding="utf-8"), str(BENCH), "exec"), ns)
    return ns["CASES"]


def _size(code):
    try:
        return sum(1 for _ in ast.walk(ast.parse(code)))
    except Exception:
        return 10 ** 9


def _signature(code):
    """最外層每個函式的名稱與參數。"""
    try:
        tree = ast.parse(code)
    except Exception:
        return None
    return sorted((n.name, ast.dump(n.args)) for n in tree.body if isinstance(n, ast.FunctionDef))


def _imports(code):
    try:
        tree = ast.parse(code)
    except Exception:
        return None
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            out.add(n.module or "")
    return out


class _Slow(Exception):
    pass


def _alarm(signum, frame):
    raise _Slow()


def _run(code, calls):
    """執行一段程式，依序呼叫，回傳每次的結果（repr）或例外種類。"""
    out = []
    old = signal.signal(signal.SIGALRM, _alarm) if hasattr(signal, "SIGALRM") else None
    try:
        if old is not None:
            signal.alarm(2)
        ns = {}
        try:
            exec(compile(code, "<zagan>", "exec"), ns)
        except _Slow:
            return ["逾時"]
        except Exception as e:
            return [f"載入出錯 {type(e).__name__}"]
        for name, args in calls:
            try:
                out.append(repr(ns[name](*copy.deepcopy(args))))
            except _Slow:
                out.append("逾時")
                break
            except Exception as e:
                out.append(f"例外 {type(e).__name__}")
    finally:
        if old is not None:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)
    return out


_EXAMPLE_CALLS = {
    "def f(x):\n    return x + 1\n": [("f", (1,)), ("f", (-3,))],
    "def g(a, b):\n    return a * b\n": [("g", (2, 3)), ("g", ("ab", 2))],
}


def _calls_for(code):
    if code in _EXAMPLE_CALLS:
        return _EXAMPLE_CALLS[code]
    for c in _cases():
        if c["code"] == code:
            return c["calls"]
    return []


INPUTS = {"code": st.sampled_from([c["code"] for c in _cases() if c["kind"] != "heldout"])}

NAME = "shrink_code"
SIGNATURE = "def shrink_code(code: str) -> str"
DESCRIPTION = ("扎岡的精煉器，不用 AI：code 是一段已經通過檢查的 Python 程式碼（一個或幾個函式，可能有 import）。"
               "回傳一段行為完全一樣、但語法節點更少的程式碼。只做保證安全的刪減，例如："
               "刪掉沒用到的 import、刪掉 return 或 raise 後面永遠跑不到的程式、刪掉多餘的 pass、"
               "把 if True / if False / while False 化簡、把只用一次的暫存變數代回去、把常數算式先算好。"
               "凡是可能改變結果、例外或副作用的改寫都不准做（例如有呼叫函式的那一行不能因為結果沒用到就刪掉）。"
               "沒有能安全刪減的地方時，原樣回傳輸入的字串。")

RULES = [
    {"id": "R1", "text": "回傳的是語法正確的 Python 程式碼字串",
     "check": lambda i, o: isinstance(o, str) and _size(o) < 10 ** 9},
    {"id": "R2", "text": "語法節點數不會比原本多",
     "check": lambda i, o: _size(o) <= _size(i["code"])},
    {"id": "R3", "text": "原本最外層的每個函式都還在，名稱和參數都沒變，也沒有多出新的",
     "check": lambda i, o: _signature(o) == _signature(i["code"])},
    {"id": "R4", "text": "不引入原本沒有的模組",
     "check": lambda i, o: _imports(o) is not None and _imports(o) <= _imports(i["code"])},
    {"id": "R5", "text": "行為不變：用同一串呼叫去跑原本和新的程式碼，每次的回傳值和例外種類都一樣",
     "check": lambda i, o: _run(o, _calls_for(i["code"])) == _run(i["code"], _calls_for(i["code"]))},
    {"id": "R6", "text": "節點數沒有變少時，要原樣回傳輸入的字串，一個字都不改",
     "check": lambda i, o: _size(o) < _size(i["code"]) or o == i["code"]},
]

EXAMPLES = [
    ({"code": "def f(x):\n    return x + 1\n"}, "def f(x):\n    return x + 1\n"),
    ({"code": "def g(a, b):\n    return a * b\n"}, "def g(a, b):\n    return a * b\n"),
]

GATE_MIN = 22

BENCHMARK_TEXT = ("固定題庫有三種程式：24 段有多餘部分、可以安全縮短的程式；15 個陷阱，看起來能刪，其實刪了回傳值或例外就會變；"
                  "12 段保留題只記分。每一段都會用一串固定的呼叫比對前後行為。門檻："
                  "全部 51 段一段都不准弄壞（行為、函式名稱與參數都要一樣，沒變短就要原樣回傳），"
                  "而且 24 段可縮短的程式裡至少要真的縮短 22 段。同一段程式精煉兩次結果要一模一樣。")


def BENCHMARK(shrink):
    for rel, h in MANIFEST.items():
        if hashlib.sha256((_ROOT / rel).read_bytes()).hexdigest() != h:
            return {"passed": False, "reasons": [f"題庫檔案 {rel} 被改過"], "summary": "題庫遭竄改"}
    reasons, details = [], {}
    shrunk = {"shrink": 0, "heldout": 0}
    total = {"shrink": 0, "heldout": 0}
    broken = []
    for c in _cases():
        code = c["code"]
        try:
            a = shrink(code)
            b = shrink(code)
        except Exception as e:
            broken.append(c["name"])
            details[c["name"]] = {"kind": c["kind"], "ok": False, "why": f"出錯 {type(e).__name__}"}
            continue
        ok = (isinstance(a, str) and a == b and (_size(a) < _size(code) or a == code)
              and _signature(a) == _signature(code)
              and _imports(a) is not None and _imports(a) <= _imports(code)
              and _run(a, c["calls"]) == _run(code, c["calls"]))
        smaller = ok and _size(a) < _size(code)
        if not ok:
            broken.append(c["name"])
        if c["kind"] in total:
            total[c["kind"]] += 1
            shrunk[c["kind"]] += smaller
        details[c["name"]] = {"kind": c["kind"], "ok": ok, "smaller": smaller}
    if broken:
        reasons.append(f"有 {len(broken)} 段程式被精煉壞了（行為、函式或格式變了）")
    if shrunk["shrink"] < GATE_MIN:
        reasons.append(f"可縮短的 {total['shrink']} 段只縮短了 {shrunk['shrink']} 段，門檻是 {GATE_MIN} 段")
    summary = (f"縮短 {shrunk['shrink']}/{total['shrink']}（門檻 {GATE_MIN}），弄壞 {len(broken)} 段，"
               f"保留題縮短 {shrunk['heldout']}/{total['heldout']}")
    return {"passed": not reasons, "reasons": reasons, "summary": summary, "details": details,
            "gate": [shrunk["shrink"], total["shrink"]], "broken": broken,
            "heldout": [shrunk["heldout"], total["heldout"]]}

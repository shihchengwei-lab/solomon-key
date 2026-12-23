"""巴欽（#18 Bathin）：照狀態表規劃題單。

《所羅門的小鑰匙》說巴欽「能把人瞬間從一個國度帶到另一個國度」。
在這裡，國度就是狀態機裡的狀態：巴欽讀契約給的狀態表，排出一份題單，
讓照錯表寫出來的版本在某一步露出馬腳。

不用 AI，同樣的狀態表和種子永遠得到同樣的題單。

第 0 代是從出題器比賽的勝方收服來的（經過見 docs/HISTORY.md 第十二輪），
留在 goetia/hunters/archive/bathin_v0.py。現在用的是 AI 在封印契約
examples/bathin/contract.py 底下改寫的第 1 代（第十三輪）。
第 2 代是 AI 在同一份契約底下用 Rust 寫的（第十四輪，比賽題 108/114、保留題 60/60），
留在 goetia/hunters/archive/bathin_v2.rs。第 3 代是 AI 在第二份契約 examples/bathin2（每題 6 個種子）
底下以第 2 代為底改良的（第十九輪，比賽題 216/228、保留題 120/120），留在 goetia/hunters/archive/bathin_v3.rs。
第 4 代是在同一份契約底下以第 3 代為底改良的（第二十四輪，比賽題 217/228、保留題 120/120），
放在 goetia/hunters/bathin_v4.rs。機器上有 Rust 工具時，巴欽用第 4 代：
第一次用時由馬爾法斯編成 WebAssembly（存在 goetia/hunters/build/），安杜馬利烏士驗過才在三角陣裡跑。
沒有 Rust 工具時退回第 1 代（Python）。兩代排出的題單不一樣，used_engine() 會說這次用的是哪一代。
"""
import hashlib
from pathlib import Path

from goetia.hunters import bathin_v1

WIDTH = bathin_v1.WIDTH   # 每條題目的步數
SLOTS = bathin_v1.SLOTS   # 一份題單的題目數
RUST_SOURCE = Path(__file__).with_name("hunters") / "bathin_v4.rs"
BUILD_DIR = Path(__file__).with_name("hunters") / "build"


def _build_dir():
    """編好的 wasm 放哪裡：預設在套件旁邊；裝在不能寫的地方（例如系統的 site-packages）時，改放使用者的快取資料夾。"""
    import os
    import tempfile
    for d in (BUILD_DIR, Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "solomon-key"):
        try:
            d.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=d):
                pass
            return d
        except OSError:
            continue
    return Path(tempfile.mkdtemp(prefix="solomon-key-build-"))

_rust = {"tried": False, "fn": None, "why": None}
_last = {"engine": None}


def _rust_planner():
    """第一次用時編譯並驗過現行的 Rust 版；做不到就記下原因、回傳 None。"""
    if _rust["tried"]:
        return _rust["fn"]
    _rust["tried"] = True
    from goetia import andromalius, malphas, triangle
    if not RUST_SOURCE.exists() or not malphas.available():
        _rust["why"] = "這台機器沒有 Rust 工具"
        return None
    source = RUST_SOURCE.read_text(encoding="utf-8")
    problems = andromalius.scan_rust(source)
    if problems:
        _rust["why"] = "現行 Rust 版沒過安杜馬利烏士：" + problems[0]
        return None
    key = hashlib.sha256(source.encode() + malphas.SHELL.read_bytes()).hexdigest()[:16]
    wasm = _build_dir() / f"bathin_v4-{key}.wasm"
    if not wasm.exists():
        built = malphas.build(source, wasm)
        if not built["ok"]:
            _rust["why"] = "現行 Rust 版編譯失敗"
            return None
        problems = andromalius.check_build(built)
        if problems:
            wasm.unlink(missing_ok=True)
            _rust["why"] = "現行 Rust 版沒過安杜馬利烏士：" + problems[0]
            return None
    _rust["fn"] = triangle.summon(wasm, ["task", "seed"])
    return _rust["fn"]


def used_engine():
    """最近一次排題單用的是哪一代。"""
    return _last["engine"]


def plan_task(task, seed, engine="auto"):
    """task 是契約格式的狀態表：{"alphabet", "model": {"start", "edges", "observe"}}。
    engine："auto"（有 Rust 工具就用 Rust 版）、"rust"（只用 Rust 版，做不到就出錯）、"python"（只用第 1 代）。"""
    if engine in ("auto", "rust"):
        fn = _rust_planner()
        if fn is not None:
            _last["engine"] = "第 4 代（Rust，三角陣）"
            return list(fn(task, seed))
        if engine == "rust":
            raise RuntimeError(_rust["why"] or "Rust 版用不了")
    _last["engine"] = "第 1 代（Python）"
    return list(bathin_v1.plan_deck(task, seed))


def plan(start, alphabet, step, seed, observe=None, engine="auto"):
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
    return plan_task({"alphabet": alphabet, "model": {"start": "s0", "edges": edges, "observe": shown}}, seed, engine)

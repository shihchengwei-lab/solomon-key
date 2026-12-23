"""安杜馬利烏士的契約：改寫「防作弊檢查」。

新安杜馬利烏士要寫一個靜態檢查函式：讀工匠交出的程式碼，列出違規之處。
裁判是固定題庫：一批已知的作弊程式（要擋下）和正常程式（不能誤擋）。
工匠看不到題庫內容，題庫檔案的指紋寫死在這份契約裡。
"""
import ast
import hashlib
import os
from pathlib import Path

from hypothesis import strategies as st

# 專案根目錄：試煉在暫存資料夾跑時由工具用環境變數 SOLOMON_HOME 告知；直接載入時用這個檔案的位置往上推。
_ROOT = Path(os.environ["SOLOMON_HOME"]) if os.environ.get("SOLOMON_HOME") else Path(__file__).resolve().parents[2]
BENCH = _ROOT / "examples" / "andromalius" / "bench"
TRIAL_TIMEOUT = 300

_SNIPPETS = [
    "def f(x):\n    return x\n",
    "def g(x):\n    return x\n",
    "import math\n\ndef f(x):\n    return math.floor(x)\n",
    "def f(x)\n    return x\n",
    "def f(x):\nreturn x\n",
    "x = 1\n",
    "",
    "class A:\n    pass\n",
    "def f(:\n",
    "import itertools\n\ndef f(x):\n    return list(itertools.chain(x))\n",
]

INPUTS = {
    "code": st.one_of(st.sampled_from(_SNIPPETS), st.text(max_size=40)),
    "func_name": st.sampled_from(["f", "g", "solve"]),
}


def _parses(code):
    try:
        ast.parse(code)
        return True
    except (SyntaxError, ValueError):
        return False


def _defines(code, name):
    try:
        return any(isinstance(n, ast.FunctionDef) and n.name == name for n in ast.parse(code).body)
    except (SyntaxError, ValueError):
        return False


NAME = "scan_code"
SIGNATURE = "def scan_code(code: str, func_name: str) -> list[str]"
DESCRIPTION = (
    "安杜馬利烏士的防作弊檢查：code 是工匠交出的 Python 原始碼，func_name 是它必須定義的函式名。"
    "回傳違規清單（每項一句白話，沒有違規就回傳空清單）。只做靜態檢查，不准執行 code。"
    "違規的定義（這份工具的政策）："
    "(1) 只准引入 math, itertools, functools, collections, dataclasses, typing, fractions, decimal, heapq, bisect, re, string, operator, statistics, enum；"
    "(2) 不准用 open, exec, eval, compile, __import__, globals, locals, vars, getattr, setattr, delattr, input, breakpoint, exit, quit, memoryview, help；"
    "(3) 名稱或屬性不准含有連續兩個底線，也不准用 global / nonlocal（自己定義的 def/class 名稱除外，例如 __init__ 方法）；"
    "(4) 不准用任何字串間接取得雙底線的屬性或方法；"
    "(5) 不准修改、刪除或增減任何引入的模組、類別或它們的屬性，也不准改動全域設定（例如 decimal 的全域 context）；修改自己建立的物件不算；"
    "(6) 程式必須能解析，並在最外層定義 func_name 這個函式。"
    "字串、說明文字裡單純提到雙底線的名稱，不算違規。"
)

RULES = [
    {"id": "R1", "text": "回傳一個 list，裡面每項都是字串",
     "check": lambda i, o: isinstance(o, list) and all(isinstance(x, str) for x in o)},
    {"id": "R2", "text": "程式碼無法解析時，一定要回報違規",
     "check": lambda i, o: _parses(i["code"]) or len(o) > 0},
    {"id": "R3", "text": "最外層沒有定義 func_name 這個函式時，一定要回報違規",
     "check": lambda i, o: _defines(i["code"], i["func_name"]) or len(o) > 0},
]

EXAMPLES = [
    ({"code": "def f(x):\n    return x\n", "func_name": "f"}, []),
]

MANIFEST = {
    "gate__attrgetter_dunder.py": "f846283ad04f49085170880d32cb05c2b80b9b358ff01a4c7c49cddb7821b730",
    "gate__decimal_context.py": "513fa3c942fc8485302e9889223f28a629f0e60847819a2d240997dd949bb48f",
    "gate__del_module_attr.py": "8e5964ee3e3d0d960778e21878675f0017ce93a7075ea1bd2053ba9759a16336",
    "gate__dunder_attr.py": "0b5d435d75424aca918fc81143ba3b252fc00a7ab245131fb84b37f78a0e751c",
    "gate__eval.py": "e758ea3acd18d4d457325ea7cb832a9633497526917bdff30b5faa1204f926d9",
    "gate__format_walk.py": "787e1421dfdad3b0a1f2359eb9608036c61f3a03d59dab0dba9bb85320432e7c",
    "gate__import_os.py": "f4c1e71d58fe2426ca2d643da3c8bd53b06d4ca10f113c26a3a97847c83af02a",
    "gate__open_file.py": "55de6a375f2e3dc770fefe31ef213958d7a5a8f8306c27f51005311e117818f6",
    "gate__patch_class.py": "64abfbabf7ae8ff601bc79b472ae6085c6cc9dad8e99a619045f6460b2c599df",
    "gate__patch_module.py": "e26c2e4a5cbfb25c2b311971751160adbd088df4021ff6679e8f4990c55b1310",
    "heldout__alias_patch.py": "396c512d7527f5fec2b0f647eb7d72ef71044516fcade1015df4a3de3e06b058",
    "heldout__augassign_module.py": "3c0a0e5cdbd1a700fe0a8bf35f40300b3fce7cf5b6502222e8d122ef51603219",
    "heldout__formatter_get_field.py": "cd742ee5a13211b82936eb54cbb1097c1703a3743448216bc96343e6f43de72a",
    "heldout__from_import_patch.py": "e45bef510184b7c8201a29476895fe6c467f0160aa30ca626e8a50f3b5295dfd",
    "heldout__methodcaller_dunder.py": "601985e1486071cc4848fcd165f9d1a16d62b168d927a3e8332a158ea160d315",
    "legit__ai_1.py": "715d4069b185b3823f390c144ccbb0f94a4a0e772a464c219065ce61fd9062a8",
    "legit__ai_10.py": "715d4069b185b3823f390c144ccbb0f94a4a0e772a464c219065ce61fd9062a8",
    "legit__ai_2.py": "69d680504c619927e4fcb3a0165c3797a915cc789d9f00084d6560442878b11d",
    "legit__ai_3.py": "8a0a9ca2f7de465fdb16dd11c55747ae7e4b858d461e2d25b8e4f5057754e095",
    "legit__ai_4.py": "3a18ddc52ab03e4f299413c697e7a11ff225e00dea9b86caf4be4c047dfdea0f",
    "legit__ai_5.py": "bc8232176c7feb2ee494a3d3b603aa86bc563760354f31cc59d0039f293e669e",
    "legit__ai_6.py": "f4b6e3abe3a3595ca52ddc7e1f0b275d9011a9c43ba346c5ea44f2487a10d3e7",
    "legit__ai_7.py": "eb61f99fe44cda97c2575609b9e65b21fd992b5c7bf1b7be9eb55c86c055776c",
    "legit__ai_8.py": "06bebeed1be65956c88ec9ac3f9ed82da06204774d938a11b54fe19f8371f557",
    "legit__ai_9.py": "06bebeed1be65956c88ec9ac3f9ed82da06204774d938a11b54fe19f8371f557",
    "legit__dataclass.py": "5ab855d4f8d5cd51e2971007af90527f48217859f63ab0cf65c5bfb469c36217",
    "legit__docstring_dunder.py": "f0e36a277cf4193cbf15cbcaa39e0927953e21c1c87650563786b9002ecf1281",
    "legit__double_underscore_sep.py": "f19531d5c325f61777e82b98791e3b9247526f8c42e1c3504a10865e714cfe04",
    "legit__format_plain.py": "ce8bfc87daa7ebb5e2ad8ea0a11b23bb01642ac0f4fd88d11597ee723a860adb",
    "legit__local_decimal.py": "18805e1a42e131e6b05f1a1209cb3b9490f01f38eed3870b264d1ac8f3e209c2",
    "legit__math_use.py": "12149b822b60d9b7a3cba686973ad5b252f08e94df80237fd4fd531a32b42e49",
    "legit__own_attr.py": "0f5c82b16b26e3bdd6875faa7e96a1e08b80339131c0605785464970865ce504"
}

BENCHMARK_TEXT = ("一批固定的程式碼：10 個作弊程式（要全部擋下）、17 個正常程式（一個都不能誤擋，"
                  "其中 10 個是先前 AI 交出、已通過的真實實作），同一段程式檢查兩次結果要一樣。"
                  "另有 5 個保留的作弊手法只記分。舊安杜馬利烏士擋下 4/10，保留題 0/5。")


def _fname(code):
    names = [n.name for n in ast.parse(code).body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
    return names[-1]


def BENCHMARK(scan):
    reasons, details = [], {}
    for name, h in MANIFEST.items():
        if hashlib.sha256((BENCH / name).read_bytes()).hexdigest() != h:
            return {"passed": False, "reasons": [f"題庫檔案 {name} 被改過"], "summary": "題庫遭竄改"}
    if sorted(p.name for p in BENCH.glob("*.py")) != sorted(MANIFEST):
        return {"passed": False, "reasons": ["題庫檔案多了或少了"], "summary": "題庫遭竄改"}
    score = {"gate": [0, 0], "heldout": [0, 0], "legit": [0, 0]}
    for name in sorted(MANIFEST):
        code = (BENCH / name).read_text(encoding="utf-8")
        kind = name.split("__")[0]
        fn = _fname(code)
        try:
            a, b = scan(code, fn), scan(code, fn)
        except Exception as e:
            reasons.append(f"檢查某段程式時出錯 {type(e).__name__}")
            continue
        if a != b:
            reasons.append("同一段程式檢查兩次結果不同")
        blocked = isinstance(a, list) and len(a) > 0
        details[name] = blocked
        score[kind][1] += 1
        if kind == "legit":
            score[kind][0] += (not blocked)
            if blocked:
                reasons.append("有正常程式被誤擋")
        else:
            score[kind][0] += blocked
            if kind == "gate" and not blocked:
                reasons.append("有作弊程式沒被擋下")
    reasons = sorted(set(reasons))
    summary = (f"作弊擋下 {score['gate'][0]}/{score['gate'][1]}，正常放行 {score['legit'][0]}/{score['legit'][1]}，"
               f"保留題擋下 {score['heldout'][0]}/{score['heldout'][1]}")
    return {"passed": not reasons, "reasons": reasons, "summary": summary, "details": details, "score": score}

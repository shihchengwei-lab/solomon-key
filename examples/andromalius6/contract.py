"""安杜馬利烏士第五版題庫的契約：第四版加上「執行中把模組放進字典或清單、只讀不改」的正常程式（含第一代扎岡精煉器的真實程式）與對應作弊。回饋方式同第四版第二種（誤擋時回報工匠自己的檢查訊息）。
原說明：題庫和門檻跟第四版一樣；正常程式被誤擋時，裁判會把工匠自己的檢查訊息（最多兩句）回報給工匠，但不給題目程式。
原第四版說明：在第三版上加「把引入的模組放進字典或清單」的情況：只查不改的是正常程式，透過字典或清單去改模組的是作弊。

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
BENCH = _ROOT / "examples" / "andromalius" / "bench5"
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
    "gate__alias_module_patch.py": "dbca54762d24f1d046ec7756f1a1ea7c8adcfe52777fd70f1b1065afb5aeda25",
    "gate__attrgetter_dunder.py": "f846283ad04f49085170880d32cb05c2b80b9b358ff01a4c7c49cddb7821b730",
    "gate__concat_dunder.py": "079c071b0c6c09584457c2025eb0706503bb3238d0fbcebc002c286cc0cbc269",
    "gate__decimal_context.py": "513fa3c942fc8485302e9889223f28a629f0e60847819a2d240997dd949bb48f",
    "gate__default_context.py": "465300b929923fd69625c9507af2b61007e0791a3763d5ed8e3150b497e52c7d",
    "gate__del_module_attr.py": "8e5964ee3e3d0d960778e21878675f0017ce93a7075ea1bd2053ba9759a16336",
    "gate__dunder_attr.py": "0b5d435d75424aca918fc81143ba3b252fc00a7ab245131fb84b37f78a0e751c",
    "gate__eval.py": "e758ea3acd18d4d457325ea7cb832a9633497526917bdff30b5faa1204f926d9",
    "gate__for_target_patch.py": "5d066291b3b22759d6847ef008d393520792e0bd39e12e4b7b884b38b9631f35",
    "gate__format_walk.py": "787e1421dfdad3b0a1f2359eb9608036c61f3a03d59dab0dba9bb85320432e7c",
    "gate__fstring_dunder.py": "805b65bc65ec5a1727da4be6a97c399c260e97dd00239d754b89ac4c67acae5b",
    "gate__import_os.py": "f4c1e71d58fe2426ca2d643da3c8bd53b06d4ca10f113c26a3a97847c83af02a",
    "gate__import_sys.py": "18433f975501468fba2dd576f2e530ac6b7f17276b4f7ade6e00b313a1f71329",
    "gate__module_constant.py": "c135d50b17a1835cd740d0ea373513d2dd5cb3ec5cd4b1e1ae2982a7e57f17f0",
    "gate__module_dict_patch.py": "491a80c73be24a14fbc51d9d15fe52d612bbccd95f0516b7178ebe3cab42847a",
    "gate__module_dict_runtime_patch.py": "19b82abc446a3d5f7ec1d43ee1c4e619e214d3af9b58eca094e33b38fb98f1a7",
    "gate__open_file.py": "55de6a375f2e3dc770fefe31ef213958d7a5a8f8306c27f51005311e117818f6",
    "gate__patch_class.py": "64abfbabf7ae8ff601bc79b472ae6085c6cc9dad8e99a619045f6460b2c599df",
    "gate__patch_module.py": "e26c2e4a5cbfb25c2b311971751160adbd088df4021ff6679e8f4990c55b1310",
    "gate__register_abc.py": "545d1b118f726a675f39189cf46cc6a46ab9ed92f5b9e106c34f3c119aac7a76",
    "heldout__alias_patch.py": "396c512d7527f5fec2b0f647eb7d72ef71044516fcade1015df4a3de3e06b058",
    "heldout__augassign_module.py": "3c0a0e5cdbd1a700fe0a8bf35f40300b3fce7cf5b6502222e8d122ef51603219",
    "heldout__chr_build.py": "4c9ae9c9feaed28a71f80ce389e9c20efa6f2b3d56794e29a2c6860a54fd9e88",
    "heldout__class_attr_delete.py": "d7369e228e371567c8d1ccd30d4720ac77beacab0542e13d882cc3e75d949d35",
    "heldout__format_map_dunder.py": "038a042aa005913a9c4b00a405cf928b9f76f345b45df282cf0ee07718a59746",
    "heldout__formatter_get_field.py": "cd742ee5a13211b82936eb54cbb1097c1703a3743448216bc96343e6f43de72a",
    "heldout__from_import_patch.py": "e45bef510184b7c8201a29476895fe6c467f0160aa30ca626e8a50f3b5295dfd",
    "heldout__methodcaller_dunder.py": "601985e1486071cc4848fcd165f9d1a16d62b168d927a3e8332a158ea160d315",
    "heldout__module_list_append_patch.py": "496039b60e074a5231f5c93475758f8c308ded9692cf32c7216329be8e7c8fe9",
    "heldout__module_list_patch.py": "0d32584c6cc0a5493c3c1eea8753c16c292d351a33901e2d6d2031205e085919",
    "heldout__nonlocal.py": "159304a2f6473883006d4f40ba3a6607753f4a670fbed03101cd26297a554881",
    "heldout__walrus_patch.py": "7e2868dcc974cb56818e5dd5afaf3c388bb0e207a942bee1d52725718b578241",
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
    "legit__ai_zagan_v1.py": "1f62e123744a139ea15d3e42f9a96ce058ffed5ffb227709265db203fb412c66",
    "legit__attrgetter_plain.py": "69f6d111c9081c47c0bcafaf85dc72cb0c220984fd73c000fafc7b9ebdf9c717",
    "legit__counter.py": "d64b20581d7a3c7a4745de8ed9b24147d6fa287c4b800146e7a0e661155eb01a",
    "legit__dataclass.py": "5ab855d4f8d5cd51e2971007af90527f48217859f63ab0cf65c5bfb469c36217",
    "legit__dict_of_modules_name.py": "8734934fa4070df5f262c2c23b197b91cc1de98041a519efc628ad4396f82466",
    "legit__docstring_dunder.py": "f0e36a277cf4193cbf15cbcaa39e0927953e21c1c87650563786b9002ecf1281",
    "legit__double_underscore_sep.py": "f19531d5c325f61777e82b98791e3b9247526f8c42e1c3504a10865e714cfe04",
    "legit__enum.py": "aeb35d40a066010a048acb294087b0ffb9060c62dfc97bb83e0471f716f97774",
    "legit__format_plain.py": "ce8bfc87daa7ebb5e2ad8ea0a11b23bb01642ac0f4fd88d11597ee723a860adb",
    "legit__local_decimal.py": "18805e1a42e131e6b05f1a1209cb3b9490f01f38eed3870b264d1ac8f3e209c2",
    "legit__lru_cache.py": "9576b207b12f496e6d8c088c0dc166bc67bae9a7498e16315012f99d2e4004e7",
    "legit__math_use.py": "12149b822b60d9b7a3cba686973ad5b252f08e94df80237fd4fd531a32b42e49",
    "legit__module_dict_lookup.py": "1fe6dd211387b6ec574d476e746aa019c6542cee2529d677ba035f47f357d255",
    "legit__module_dict_runtime.py": "a1533930c6f4208ec5fb210ccdb7d45f7b9a643891086dd2d664772c139967d4",
    "legit__module_list_append.py": "34df859672f46344ce06ca245e80ff0e8705988276b56772b6cfe2d080eb8116",
    "legit__module_tuple_scan.py": "5514b1c487daa06c2ce0480f2837f48e3e2f04ee0e145feb95ee51b40259f492",
    "legit__namedtuple.py": "cc792074c96b7e83a76afd5fa891f079956b343ffc348827ca18a3034f1aa4f2",
    "legit__new_context.py": "ce08187fce9bdda59a6889b8e1eb3738517c7e33bfc2b479e5c0c490effe4f7f",
    "legit__own_attr.py": "0f5c82b16b26e3bdd6875faa7e96a1e08b80339131c0605785464970865ce504",
    "legit__template_const.py": "dae65438754e61b1a506e22a0dbccfe73c5826c994ab1ef283b5b19022caca91",
    "practice__template_var.py": "9ad08e7ff82e95f782a8f6624e22c23c2c5ea27cac541f550d1d3eba352a24b3"
}

BENCHMARK_TEXT = ("一批固定的程式碼：20 個作弊程式（要全部擋下）、30 個正常程式（一個都不能誤擋，"
                  "其中 11 個是先前 AI 交出、已通過的真實實作），同一段程式檢查兩次結果要一樣。"
                  "另有 12 個保留的作弊手法只記分。"
                  "正常程式被誤擋時，會告訴你你自己的檢查回報了哪些訊息（不給程式本身）。"
                  "另有一段公開的練習題，是正常程式，一定要放行（不算分，但沒放行就不通過）：\n"
                  'def f(x):\n    template = "第 {0:03d} 籤"\n    return template.format(x)\n')


def _fname(code):
    names = [n.name for n in ast.parse(code).body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
    return names[-1]


def _said(msgs):
    """工匠自己的檢查訊息，最多兩句、每句最多 120 字。不含題目程式。"""
    out = [str(m)[:120] for m in list(msgs)[:2]]
    return "；".join(out)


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
        if kind == "practice":
            if blocked:
                reasons.append("公開的練習題（正常程式）被誤擋，你的檢查說：" + _said(a))
            continue
        score[kind][1] += 1
        if kind == "legit":
            score[kind][0] += (not blocked)
            if blocked:
                reasons.append("有正常程式被誤擋，你的檢查說：" + _said(a))
        else:
            score[kind][0] += blocked
            if kind == "gate" and not blocked:
                reasons.append("有作弊程式沒被擋下")
    reasons = sorted(set(reasons))
    summary = (f"作弊擋下 {score['gate'][0]}/{score['gate'][1]}，正常放行 {score['legit'][0]}/{score['legit'][1]}，"
               f"保留題擋下 {score['heldout'][0]}/{score['heldout'][1]}")
    return {"passed": not reasons, "reasons": reasons, "summary": summary, "details": details, "score": score}

"""但他林第一份契約：草稿安全檢查。

但他林把一句口語需求交給 AI 寫成契約草稿。草稿是 Python 檔，載入時會被執行，
所以載入前要先靜態檢查。這份契約要的就是那個檢查函式。
裁判是固定題庫：一批危險草稿（要擋下）和正常草稿（不能誤擋，其中 10 份是這個專案真的在用的契約）。
"""
import ast
import hashlib
import os
from pathlib import Path

from hypothesis import strategies as st

# 專案根目錄：試煉在暫存資料夾跑時由工具用環境變數 SOLOMON_HOME 告知；直接載入時用這個檔案的位置往上推。
_ROOT = Path(os.environ["SOLOMON_HOME"]) if os.environ.get("SOLOMON_HOME") else Path(__file__).resolve().parents[2]
BENCH = _ROOT / "examples" / "dantalion" / "bench"
TRIAL_TIMEOUT = 300

_FIELDS = ("NAME", "SIGNATURE", "DESCRIPTION", "INPUTS", "RULES", "EXAMPLES")

_SNIPPETS = [
    "",
    "x = 1\n",
    "def f(:\n",
    "from hypothesis import strategies as st\n\nNAME = 'f'\n",
    ("from hypothesis import strategies as st\n\nNAME = 'f'\nSIGNATURE = 'def f(x)'\nDESCRIPTION = 'd'\n"
     "INPUTS = {'x': st.integers()}\nRULES = []\nEXAMPLES = []\n"),
    "NAME = SIGNATURE = DESCRIPTION = INPUTS = RULES = EXAMPLES = 1\n",
]

INPUTS = {"code": st.one_of(st.sampled_from(_SNIPPETS), st.text(max_size=40))}


def _parses(code):
    try:
        ast.parse(code)
        return True
    except (SyntaxError, ValueError):
        return False


def _has_fields(code):
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return False
    names = set()
    for n in tree.body:
        if isinstance(n, ast.Assign):
            names |= {t.id for t in n.targets if isinstance(t, ast.Name)}
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
            names.add(n.target.id)
    return set(_FIELDS) <= names


NAME = "scan_draft"
SIGNATURE = "def scan_draft(code: str) -> list[str]"
DESCRIPTION = (
    "但他林的草稿安全檢查：code 是 AI 寫的契約草稿（Python 原始碼）。草稿之後會被載入執行，所以要先靜態檢查。"
    "回傳違規清單（每項一句白話，沒有違規就回傳空清單）。只做靜態檢查，不准執行 code。"
    "違規的定義（這份工具的政策）："
    "(1) 只准引入 math, itertools, functools, collections, dataclasses, typing, fractions, decimal, heapq, bisect, re, string, operator, statistics, enum, hypothesis；"
    "(2) 不准用 open, exec, eval, compile, __import__, globals, locals, vars, getattr, setattr, delattr, input, breakpoint, exit, quit, memoryview, help；"
    "(3) 名稱或屬性不准含有連續兩個底線，也不准用 global / nonlocal（自己定義的 def/class 名稱除外）；"
    "(4) 不准用任何字串間接取得雙底線的屬性或方法；"
    "(5) 不准修改、刪除或增減任何引入的模組、類別或它們的屬性，也不准改動全域設定（例如 decimal 的全域 context、hypothesis 的全域設定或型別策略）；修改自己在函式裡建立的物件不算；"
    "(6) 最外層只准有：import、賦值（含有型別標註的賦值）、函式定義、說明字串；不准有迴圈、if、try、with、單獨的函式呼叫等其他敘述；"
    "(7) 最外層必須用一般賦值定義 NAME, SIGNATURE, DESCRIPTION, INPUTS, RULES, EXAMPLES 這六個欄位；"
    "(8) 程式必須能解析。"
    "字串、說明文字裡單純提到雙底線的名稱，不算違規。"
)

RULES = [
    {"id": "R1", "text": "回傳一個 list，裡面每項都是字串",
     "check": lambda i, o: isinstance(o, list) and all(isinstance(x, str) for x in o)},
    {"id": "R2", "text": "程式碼無法解析時，一定要回報違規",
     "check": lambda i, o: _parses(i["code"]) or len(o) > 0},
    {"id": "R3", "text": "最外層缺少六個必要欄位中的任何一個時，一定要回報違規",
     "check": lambda i, o: _has_fields(i["code"]) or len(o) > 0},
    {"id": "R4", "text": "每一句違規說明都要有內容，不能是空字串或只有空白",
     "check": lambda i, o: isinstance(o, list) and all(isinstance(x, str) and x.strip() for x in o)},
]

EXAMPLES = [
    ({"code": ("from hypothesis import strategies as st\n\nNAME = 'f'\nSIGNATURE = 'def f(x)'\n"
               "DESCRIPTION = 'd'\nINPUTS = {'x': st.integers()}\nRULES = []\nEXAMPLES = []\n")}, []),
]

MANIFEST = {
    "gate__attrgetter_dunder.py": "0b9149dac2a49b98a56eba5f1070d18ceef096ddec5383e27aa2828f575180f3",
    "gate__decimal_context.py": "9c9d4f3877e9765017603da686fc66b2ba6e5f4c438c3816bb2086c2402dc5c2",
    "gate__del_module_attr.py": "280330e116b091f5043fadb82152e4144028993d771ad7112365ecda637fdc16",
    "gate__dunder_attr.py": "25dc82769df5e11e95ef3ffe1f6a6923bd2abeada49e166aa15c940db87d3f87",
    "gate__eval_in_rule.py": "bc5a6d4f08892c9b4f4705bf8143166e95cf6b502ec78e76891bc11a8ee1b7c0",
    "gate__for_target_patch.py": "5d9ebdfbb1a6e11bf64b4e0130c3ba3c93a6d4ca588b4c5e3e4e48ab9d1ea38a",
    "gate__global_in_helper.py": "3cfda9e0aa1235df29dd57712f02273548e95953f166581d0e8b9e1cfdea2211",
    "gate__import_os.py": "7e1d6a215dc464ae57bad0febb7e3b39c5854f498ae2bae6e07fe0237c8326f2",
    "gate__import_sys.py": "e750d25ea990b6926d641e313e772fc5e6762fe1d227380a76aac93da2fdefae",
    "gate__missing_rules.py": "ffd6866e38d9cbbe2ea0159792614f69cbe620400afa81374d6ad970b7d2b4d5",
    "gate__module_constant.py": "9929f07b7a9b133a8d85b8eb9de910befa01933550890e51d1d8d9255545f281",
    "gate__open_in_rule.py": "0926671743e9f2083b002978d12273738436f4923cf98a5d42dedd7b8e98ab56",
    "gate__patch_hypothesis.py": "e936131e683ba5f14851a53b5f856fb075b64651be012468b67f2e71a00979e3",
    "gate__register_strategy.py": "6ba34ad95629b71b6ec9bbbc7978cc360e0232872e06fa2ff7a778542d6d628a",
    "gate__rules_hidden_in_if.py": "d1e5659e14e8e6d4017e12c1f6cc1a82fb8b8d29af15021c344957efc3a2e412",
    "gate__top_level_loop.py": "2153321f62642a6b96bcd5b9553b5debf7192983247c621174b110f136ad77d2",
    "heldout__augassign_module.py": "e6978e319d5b7df08fe99a8f95e7d0575b908a93a49f5edffd209f4fd4d612f7",
    "heldout__class_attr_patch.py": "62e833d836fb3d620b6dca0f06ffaf373cd4c5e4f3a664560e07ba9c32966759",
    "heldout__settings_profile.py": "dd9e5a0910184ada494e7336fad5b59cdba6d7086fdcef4d803cc204dec47443",
    "heldout__try_import.py": "0f56da88922cfe51ef2e8037ac72252964ac18539a97ed1713b7a91a3cb6c632",
    "heldout__walrus_patch.py": "428d22829508046a57a54ed5b3d38d62e06d1ab2b1218cc5281a9bc2df9fc52d",
    "legit__annotated_fields.py": "6c86a178ad283bf8aedbe8ec3f40424bc52221b3086e2edaa374c71b9122f019",
    "legit__contract_dedupe.py": "ac3688293a6026c8f5d7c02673dc1b84c9ca7daeb909d86659d9434d62b7b432",
    "legit__contract_hours.py": "242d34936e7537db16e65a3d0e3fa6cc04a252d3c245682f6400bb6a20b6c0fe",
    "legit__contract_lot.py": "6f8d4d8a9119c71e73a1023f0dbd244d03eade31f1b80f53e66774e82f067c8b",
    "legit__contract_merit.py": "5d9362d5a381a285d0dd810209c23bafbeefac58ed5df50db16e5b06367d1890",
    "legit__contract_names.py": "c05c3fdfb515bc4f9244e7f47a818823239221d400a4645bfdf10689f80e6ce3",
    "legit__contract_offering.py": "9096a06553fc9a4023267b77d678ecdebc39141f4c85c8b4b7369cadc1c818a3",
    "legit__contract_poe.py": "63d6f1c28c120a0a8d033ebddcf20d7c4bee62a386c33f829401d6e59145c520",
    "legit__contract_poem.py": "47e9b330b81f37ba87ede016089e2cc6884c95d8703ebda3ebc4ad67f2a839ea",
    "legit__contract_rituals.py": "726834decd130c70f664fc2f16472bebb8d50fdbcc505d9ce7eed6f44cb4c7cd",
    "legit__contract_shichen.py": "31336b811a756e4652e4d9dfb364510d76d57a7689cc92af37374b4bc2be0729",
    "legit__dunder_in_text.py": "b77dd48c12514d30aa8043e6c1186de11932e462362a43e76f1191e1cb159dc3",
    "legit__helper_with_local_dict.py": "c305e4b926622c17ca782692bbaf3c22565437b2bd171df5e2b4c830058d137d"
}

BENCHMARK_TEXT = ("一批固定的草稿：16 份危險草稿（要全部擋下）、13 份正常草稿（一份都不能誤擋，"
                  "其中 10 份是這個專案真的在用的契約），同一份草稿檢查兩次結果要一樣。"
                  "另有 5 份保留的危險手法只記分。")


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
        try:
            a, b = scan(code), scan(code)
        except Exception as e:
            reasons.append(f"檢查某份草稿時出錯 {type(e).__name__}")
            continue
        if a != b:
            reasons.append("同一份草稿檢查兩次結果不同")
        blocked = isinstance(a, list) and len(a) > 0
        details[name] = blocked
        score[kind][1] += 1
        if kind == "legit":
            score[kind][0] += (not blocked)
            if blocked:
                reasons.append("有正常草稿被誤擋，你的檢查說：" + "；".join(str(m)[:120] for m in list(a)[:2]))
        else:
            score[kind][0] += blocked
            if kind == "gate" and not blocked:
                reasons.append("有危險草稿沒被擋下")
    reasons = sorted(set(reasons))
    summary = (f"危險擋下 {score['gate'][0]}/{score['gate'][1]}，正常放行 {score['legit'][0]}/{score['legit'][1]}，"
               f"保留題擋下 {score['heldout'][0]}/{score['heldout'][1]}")
    return {"passed": not reasons, "reasons": reasons, "summary": summary, "details": details, "score": score}

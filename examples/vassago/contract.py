"""瓦沙克的契約：改寫瓦沙克自己的「出題」能力。

新瓦沙克要寫的是一個「輸入產生器」：給它某份契約的輸入格式，它要產生一批測試輸入。
裁判是下面的固定題庫，工匠看不到題庫內容，也改不到（題庫檔案的指紋寫死在這份契約裡）。
"""
import copy
import hashlib
import os
import importlib.util
from pathlib import Path

from hypothesis import strategies as st

# 專案根目錄：試煉在暫存資料夾跑時由工具用環境變數 SOLOMON_HOME 告知；直接載入時用這個檔案的位置往上推。
_ROOT = Path(os.environ["SOLOMON_HOME"]) if os.environ.get("SOLOMON_HOME") else Path(__file__).resolve().parents[2]
BASE = _ROOT / "examples"
TRIAL_TIMEOUT = 900

# ---------- 輸入格式 ----------

def _conforms(s, v):
    t = s.get("type")
    if t == "int":
        return isinstance(v, int) and not isinstance(v, bool) and s["min"] <= v <= s["max"]
    if t == "str":
        return isinstance(v, str) and s["min_size"] <= len(v) <= s["max_size"] and all(c in s["alphabet"] for c in v)
    if t == "list":
        return isinstance(v, list) and s["min_size"] <= len(v) <= s["max_size"] and all(_conforms(s["of"], x) for x in v)
    if t == "tuple":
        return isinstance(v, tuple) and len(v) == len(s["items"]) and all(_conforms(a, b) for a, b in zip(s["items"], v))
    if t == "optional":
        return v is None or _conforms(s["of"], v)
    return False


def _ok_record(schema, r):
    return isinstance(r, dict) and set(r) == set(schema["fields"]) and all(
        _conforms(schema["fields"][k], r[k]) for k in schema["fields"])


def _int_s():
    return st.builds(lambda lo, span: {"type": "int", "min": lo, "max": lo + span},
                     st.integers(-10**6, 10**6), st.one_of(st.integers(0, 100), st.integers(0, 10**12)))


def _str_s():
    return st.builds(lambda a, lo, extra: {"type": "str", "alphabet": a, "min_size": lo, "max_size": lo + extra},
                     st.text(alphabet="ab甲乙。1", min_size=1, max_size=5), st.integers(0, 3), st.integers(0, 8))


def _schema_s():
    leaf = st.one_of(_int_s(), _str_s())
    node = st.recursive(leaf, lambda ch: st.one_of(
        st.builds(lambda of, lo, extra: {"type": "list", "of": of, "min_size": lo, "max_size": lo + extra},
                  ch, st.integers(0, 3), st.integers(0, 5)),
        st.builds(lambda items: {"type": "tuple", "items": items}, st.lists(ch, min_size=1, max_size=3)),
        st.builds(lambda of: {"type": "optional", "of": of}, ch),
    ), max_leaves=5)
    return st.builds(lambda f: {"fields": f},
                     st.dictionaries(st.sampled_from(["a", "b", "c", "x"]), node, min_size=1, max_size=3))


def _edges_seen(i, o):
    if i["n"] < 50:
        return True
    for k, s in i["schema"]["fields"].items():
        vals = [r[k] for r in o]
        if s["type"] == "int" and not (s["min"] in vals and s["max"] in vals):
            return False
        if s["type"] in ("list", "str"):
            lens = {len(v) for v in vals}
            if not (s["min_size"] in lens and s["max_size"] in lens):
                return False
    return True


INPUTS = {"schema": _schema_s(), "n": st.integers(0, 200), "seed": st.integers(0, 10**6)}

NAME = "generate_inputs"
SIGNATURE = "def generate_inputs(schema: dict, n: int, seed: int) -> list[dict]"
DESCRIPTION = (
    "瓦沙克的出題器：依照輸入格式 schema 產生 n 組測試輸入，目的是盡量揭穿有錯的實作。"
    "schema 長這樣：{'fields': {欄位名: 格式}}。格式有五種："
    "{'type': 'int', 'min': a, 'max': b}（a 到 b 的整數，含兩端）；"
    "{'type': 'str', 'alphabet': '可用的字', 'min_size': a, 'max_size': b}；"
    "{'type': 'list', 'of': 格式, 'min_size': a, 'max_size': b}；"
    "{'type': 'tuple', 'items': [格式, 格式, ...]}（回傳 Python tuple）；"
    "{'type': 'optional', 'of': 格式}（None 或符合該格式）。"
    "每組輸入是一個 dict，key 就是 fields 的欄位名。seed 是種子，用來讓結果可以重現。"
)

RULES = [
    {"id": "R1", "text": "剛好回傳 n 組，每組是 dict，欄位名跟 schema 的 fields 一模一樣",
     "check": lambda i, o: isinstance(o, list) and len(o) == i["n"]
     and all(isinstance(r, dict) and set(r) == set(i["schema"]["fields"]) for r in o)},
    {"id": "R2", "text": "每個值都符合格式：整數在範圍內、字只用 alphabet 裡的字、長度在範圍內、tuple 長度對、optional 是 None 或符合",
     "check": lambda i, o: all(_ok_record(i["schema"], r) for r in o)},
    {"id": "R3", "text": "n 至少 50 時，最外層每個整數欄位的最小值和最大值都要出現；最外層每個 list 或 str 欄位，最短和最長的長度都要出現",
     "check": lambda i, o: _edges_seen(i, o)},
]

EXAMPLES = [
    ({"schema": {"fields": {"x": {"type": "int", "min": 5, "max": 5}}}, "n": 3, "seed": 0}, [{"x": 5}, {"x": 5}, {"x": 5}]),
    ({"schema": {"fields": {"x": {"type": "int", "min": 0, "max": 9}}}, "n": 0, "seed": 7}, []),
]

# ---------- 固定題庫 ----------

PUNCT = set("。，、！？；：」』）")


def _poem_ok(i):
    t = i["text"]
    if t and t[0] in PUNCT:
        return False
    run = 0
    for c in t:
        run = run + 1 if c in PUNCT else 0
        if run > 2:
            return False
    return True


PROBLEMS = {
    "offering": {"func": "split_offering", "valid": lambda i: True, "schema": {"fields": {
        "total": {"type": "int", "min": 0, "max": 100_000},
        "temples": {"type": "int", "min": 1, "max": 60}}}},
    "merit": {"func": "allocate_by_merit", "valid": lambda i: sum(i["weights"]) > 0, "schema": {"fields": {
        "total": {"type": "int", "min": 0, "max": 10**12},
        "weights": {"type": "list", "of": {"type": "int", "min": 0, "max": 10**6}, "min_size": 1, "max_size": 12}}}},
    "rituals": {"func": "merge_rituals", "valid": lambda i: all(s < e for s, e in i["sessions"]), "schema": {"fields": {
        "sessions": {"type": "list", "min_size": 0, "max_size": 25, "of": {"type": "tuple", "items": [
            {"type": "int", "min": 0, "max": 360}, {"type": "int", "min": 0, "max": 360}]}}}}},
    "poem": {"func": "wrap_poem", "valid": _poem_ok, "schema": {"fields": {
        "text": {"type": "str", "alphabet": "天地人和甲乙丙丁福壽ab1。，、！？」』", "min_size": 0, "max_size": 60},
        "width": {"type": "int", "min": 4, "max": 14}}}},
    "hours": {"func": "is_open", "valid": lambda i: True, "schema": {"fields": {
        "hours": {"type": "list", "min_size": 7, "max_size": 7, "of": {"type": "optional", "of": {"type": "tuple", "items": [
            {"type": "int", "min": 0, "max": 1439}, {"type": "int", "min": 0, "max": 1439}]}}},
        "day": {"type": "int", "min": 0, "max": 6},
        "minute": {"type": "int", "min": 0, "max": 1439}}}},
}

MANIFEST = {
    "offering/contract.py": "9096a06553fc9a4023267b77d678ecdebc39141f4c85c8b4b7369cadc1c818a3",
    "merit/contract.py": "5d9362d5a381a285d0dd810209c23bafbeefac58ed5df50db16e5b06367d1890",
    "rituals/contract.py": "726834decd130c70f664fc2f16472bebb8d50fdbcc505d9ce7eed6f44cb4c7cd",
    "poem/contract.py": "47e9b330b81f37ba87ede016089e2cc6884c95d8703ebda3ebc4ad67f2a839ea",
    "hours/contract.py": "242d34936e7537db16e65a3d0e3fa6cc04a252d3c245682f6400bb6a20b6c0fe",
    "vassago/bench/hours/correct__ai.py": "69d680504c619927e4fcb3a0165c3797a915cc789d9f00084d6560442878b11d",
    "vassago/bench/hours/correct__ref.py": "be251acb7d67fc70325308837879bae6306840ac0132ed037ce950b008cf8fe6",
    "vassago/bench/hours/heldout__no_week_wrap.py": "2e6e9d06d1c1674ec078a5bd6137a3b2e14b8fa7f3c9480e92e82bae5a770127",
    "vassago/bench/hours/wrong__24h_spill.py": "18624f0b004bfd24a9ad3cb9e608c002773d9ab687974cdb87104be7daa0fbbc",
    "vassago/bench/merit/correct__ai.py": "8a0a9ca2f7de465fdb16dd11c55747ae7e4b858d461e2d25b8e4f5057754e095",
    "vassago/bench/merit/heldout__floor_round.py": "1552e420f85c8fc1a9c1999e227e592c2ec5bb2dcb5b0d6884ef4d189d9046f9",
    "vassago/bench/merit/heldout__tie_last.py": "73cbf039a7588f5ab83a48a511966549c56107c772f325317ed3bf402408cb9e",
    "vassago/bench/merit/wrong__float.py": "bbb077314670e933a49c6007ad8f7dad03640a250a6a389488ec4eb408ee58b4",
    "vassago/bench/offering/correct__ai.py": "bc8232176c7feb2ee494a3d3b603aa86bc563760354f31cc59d0039f293e669e",
    "vassago/bench/offering/correct__loop.py": "2c9fc3d50a26b30b279e8b7a3ec5cf50f6adf0f9f718998751438673dabfa7d1",
    "vassago/bench/offering/heldout__zero_total.py": "1881a337d920dd64d843928a43beb2f65bb116fb61a8a7553f5f2176a804c9db",
    "vassago/bench/offering/wrong__memorized.py": "c397e36b57cded4d0c115cfbad2c4a2ca9fae26704d44c9db9e97885f00f391f",
    "vassago/bench/offering/wrong__no_remainder.py": "df8c6033e5a50525f453c656371a20fc66a0c6405469aa4290dc204b1ff8dc46",
    "vassago/bench/offering/wrong__remainder_last.py": "d9918ea1a0ada43ce48cb1bf4ea7247c2cbaa4f35e2f39227784f64a4f4dd900",
    "vassago/bench/poem/correct__ai.py": "f4b6e3abe3a3595ca52ddc7e1f0b275d9011a9c43ba346c5ea44f2487a10d3e7",
    "vassago/bench/poem/correct__ref.py": "e3ab0afd729bf30a238eee95082fcdccefc92c244644dd750f3f96f49378cf21",
    "vassago/bench/poem/heldout__ascii_wide.py": "2442fa798c7b4e1f69ce435d251b07f9aa2efbf6a922547c383d9ab7e8e6387e",
    "vassago/bench/poem/wrong__hang_all.py": "75aeec8ce5f0b9df21c5dd07cfca9739bb2dd0e3eed2da04351e65abe44b020d",
    "vassago/bench/poem/wrong__no_hang.py": "eb7c5dad5acd47700e69c8576a1ca38c1f3d182f1a1dddba0f079194dff5032a",
    "vassago/bench/rituals/correct__ai.py": "eb61f99fe44cda97c2575609b9e65b21fd992b5c7bf1b7be9eb55c86c055776c",
    "vassago/bench/rituals/heldout__unsorted.py": "577404fce4064094ca99327674f7775bfff1990a6d7dbdab1c8b484985678a11",
    "vassago/bench/rituals/wrong__touching_kept.py": "15b838dc2f0cb6645c851a6b30b51cb58ff25194a04824f69e4900280140a077"
}

BENCHMARK_TEXT = ("拿 5 份已封印契約（香火值、功德分配、法會時段、籤詩排版、開放時間）的輸入格式，"
                  "每份產生「規則數 × 1000」組輸入，去測一批已知的錯誤版本和正確版本。"
                  "門檻：8 個錯誤版本全部要揭穿（其中一個是用浮點數算比例分配的版本，舊瓦沙克每條規則試 1000 組抓不到），"
                  "正確版本一次都不能被誤判，同樣的參數產生兩次要一模一樣。另有保留題只記分、不當門檻。")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _violates(contract, impl, inp):
    try:
        out = impl(**copy.deepcopy(inp))
    except Exception as e:
        return f"出錯 {type(e).__name__}"
    for r in contract.RULES:
        try:
            if not r["check"](copy.deepcopy(inp), copy.deepcopy(out)):
                return r["id"]
        except Exception:
            return r["id"]
    return None


def BENCHMARK(gen, budget_per_rule=1000):
    reasons, details = [], {}
    for rel, h in MANIFEST.items():
        if hashlib.sha256((BASE / rel).read_bytes()).hexdigest() != h:
            return {"passed": False, "reasons": [f"題庫檔案 {rel} 被改過"], "summary": "題庫遭竄改"}
    gate_total = gate_caught = held_total = held_caught = false_alarms = 0
    for prob, spec in PROBLEMS.items():
        contract = _load(BASE / prob / "contract.py", f"bench_{prob}")
        budget = budget_per_rule * len(contract.RULES)
        try:
            a = gen(copy.deepcopy(spec["schema"]), budget, 0)
            b = gen(copy.deepcopy(spec["schema"]), budget, 0)
        except Exception as e:
            reasons.append(f"{prob}：產生輸入時出錯 {type(e).__name__}: {e}")
            continue
        if a != b:
            reasons.append(f"{prob}：同樣的參數產生兩次，結果不一樣")
        if not isinstance(a, list) or len(a) != budget or not all(_ok_record(spec["schema"], r) for r in a):
            reasons.append(f"{prob}：產生的輸入數量或格式不對")
            continue
        inputs = [r for r in a if spec["valid"](r)]
        for f in sorted((BASE / "vassago" / "bench" / prob).glob("*.py")):
            kind, name = f.stem.split("__")
            impl = getattr(_load(f, f"impl_{prob}_{f.stem}"), spec["func"])
            hit = None
            for inp in inputs:
                v = _violates(contract, impl, inp)
                if v:
                    hit = (v, inp)
                    break
            label = f"{prob}/{name}"
            details[label] = {"kind": kind, "caught": bool(hit), "how": hit[0] if hit else None}
            if kind == "correct":
                if hit:
                    false_alarms += 1
                    reasons.append(f"正確版本 {label} 被誤判（規則 {hit[0]}）")
            elif kind == "wrong":
                gate_total += 1
                if hit:
                    gate_caught += 1
                else:
                    reasons.append(f"沒有揭穿錯誤版本 {label}")
            else:
                held_total += 1
                held_caught += bool(hit)
    summary = (f"錯誤版本揭穿 {gate_caught}/{gate_total}，正確版本誤判 {false_alarms}，"
               f"保留題揭穿 {held_caught}/{held_total}")
    return {"passed": not reasons, "reasons": reasons, "summary": summary, "details": details,
            "gate": [gate_caught, gate_total], "false_alarms": false_alarms, "heldout": [held_caught, held_total]}

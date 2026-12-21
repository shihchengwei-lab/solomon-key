"""凱姆第四版題庫的契約：題目、門檻和評分都跟第三版（caim6）一樣，只多一件事：
每道公開題附一句說明（是哪份契約、拿掉哪條規則），漏掉時改良模式會連同說明告訴工匠。保留題不附說明。

以下是第三版的說明：凱姆第三版題庫的契約（提案最多 20 個）。前一版的說明：保留題加入時辰換算、名單去重兩份從沒拿來訓練的契約（保留題從 9 種情況擴大到 16 種）「挑契約漏洞」的能力。

凱姆的做法：拿範例的正確答案，提出一批「別的答案」，看規則會不會全部放行。
新凱姆要寫的是那個「提出別的答案」的函式。
裁判是固定題庫：從 5 份已封印契約各拿掉一條規則，看新凱姆能不能指出漏洞。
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
TRIAL_TIMEOUT = 600

_leaf = st.one_of(st.integers(-10**6, 10**6), st.booleans(), st.none(),
                  st.text(alphabet="ab甲。」", max_size=6), st.floats(allow_nan=False, allow_infinity=False, width=32))
_value = st.recursive(_leaf, lambda ch: st.one_of(st.lists(ch, max_size=6),
                                                  st.lists(ch, max_size=4).map(tuple)), max_leaves=12)

INPUTS = {"value": _value}

NAME = "propose_alternatives"
SIGNATURE = "def propose_alternatives(value) -> list"
DESCRIPTION = ("凱姆的提案器：value 是某份契約範例裡的「正確答案」（可能是整數、布林、字串、None、"
               "或由它們組成的 list / tuple，可以巢狀）。回傳一批『看起來像、但不一樣』的別的答案。"
               "凱姆會拿這些答案去試契約的規則：如果某個別的答案也能通過全部規則，就代表契約少寫了規則。"
               "所以提案要盡量涵蓋各種『規則可能沒想到』的變化。")

RULES = [
    {"id": "R1", "text": "回傳一個 list",
     "check": lambda i, o: isinstance(o, list)},
    {"id": "R2", "text": "最多 20 個提案",
     "check": lambda i, o: len(o) <= 20},
    {"id": "R3", "text": "每個提案都和原本的 value 不同（用 == 比較）",
     "check": lambda i, o: all(not _eq(x, i["value"]) for x in o)},
]


def _eq(a, b):
    try:
        return bool(a == b)
    except Exception:
        return False


EXAMPLES = []

MANIFEST = {
    "offering/contract.py": "9096a06553fc9a4023267b77d678ecdebc39141f4c85c8b4b7369cadc1c818a3",
    "merit/contract.py": "5d9362d5a381a285d0dd810209c23bafbeefac58ed5df50db16e5b06367d1890",
    "rituals/contract.py": "726834decd130c70f664fc2f16472bebb8d50fdbcc505d9ce7eed6f44cb4c7cd",
    "poem/contract.py": "47e9b330b81f37ba87ede016089e2cc6884c95d8703ebda3ebc4ad67f2a839ea",
    "hours/contract.py": "242d34936e7537db16e65a3d0e3fa6cc04a252d3c245682f6400bb6a20b6c0fe",
    "lot/contract.py": "6f8d4d8a9119c71e73a1023f0dbd244d03eade31f1b80f53e66774e82f067c8b",
    "names/contract.py": "c05c3fdfb515bc4f9244e7f47a818823239221d400a4645bfdf10689f80e6ce3",
    "poe/contract.py": "63d6f1c28c120a0a8d033ebddcf20d7c4bee62a386c33f829401d6e59145c520",
    "shichen/contract.py": "31336b811a756e4652e4d9dfb364510d76d57a7689cc92af37374b4bc2be0729",
    "dedupe/contract.py": "ac3688293a6026c8f5d7c02673dc1b84c9ca7daeb909d86659d9434d62b7b432",
    "donation/contract.py": "0a5b65a221e2ab512407ca77d4226a5b22279cf53bd2c7d4b59bcc5331a256b6"
}

GATE = ["offering", "merit", "rituals", "lot", "names"]
HELDOUT = ["poem", "hours", "shichen", "dedupe", "donation"]

# 這幾種「拿掉一條規則」的情況，拿掉的規則被同一份契約的其他規則涵蓋，拿掉後不會出現任何漏洞，
# 或者用範例怎麼找都找不到漏洞，所以不計分（第二十輪查出來的）。
UNREACHABLE = {("merit", "R2"), ("merit", "R4"), ("rituals", "R2"),
               ("poem", "R2"), ("hours", "R1"), ("hours", "R4"), ("dedupe", "R1"),
               ("donation", "R1"), ("donation", "R2")}
GATE_MIN = 18

BENCHMARK_TEXT = ("從香火值、功德分配、法會時段、籤號格式化、拆疏文名單五份契約，每次拿掉一條規則，"
                  "用你的提案去試範例：只要某個提案和範例答案不同、卻能通過剩下的規則，就算揭穿漏洞。"
                  "拿掉後根本不會有漏洞的情況不計分，五份契約共 19 種情況，每個範例答案最多只能提 20 個別的答案，"
                  "門檻是至少揭穿 18 個。另有五份契約的 15 種情況當保留題，只記分。")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _passes(rules, inp, out):
    for r in rules:
        try:
            if not r["check"](copy.deepcopy(inp), copy.deepcopy(out)):
                return False
        except Exception:
            return False
    return True


def BENCHMARK(propose):
    for rel, h in MANIFEST.items():
        if hashlib.sha256((BASE / rel).read_bytes()).hexdigest() != h:
            return {"passed": False, "reasons": [f"題庫檔案 {rel} 被改過"], "summary": "題庫遭竄改"}
    reasons, details = [], {}
    found = {"gate": 0, "heldout": 0}
    total = {"gate": 0, "heldout": 0}
    for prob in GATE + HELDOUT:
        group = "gate" if prob in GATE else "heldout"
        c = _load(BASE / prob / "contract.py", f"caim_{prob}")
        props = []
        for inp, exp in c.EXAMPLES:
            try:
                a = propose(copy.deepcopy(exp))
                b = propose(copy.deepcopy(exp))
            except Exception as e:
                return {"passed": False, "reasons": [f"{prob}：提案時出錯 {type(e).__name__}: {e}"], "summary": "出錯"}
            if not _eq(a, b) or repr(a) != repr(b):
                reasons.append(f"{prob}：同一個 value 提案兩次結果不同")
            if not isinstance(a, list) or len(a) > 20:
                return {"passed": False, "reasons": [f"{prob}：提案不是 list 或超過 20 個"], "summary": "格式不對"}
            props.append((inp, exp, a))
        # 完整契約不應該有任何提案過關（這些契約的答案是唯一的）
        for inp, exp, a in props:
            for m in a:
                if not _eq(m, exp) and _passes(c.RULES, inp, m):
                    reasons.append(f"{prob}：完整契約也被放行了一個提案，題庫或規則有問題")
                    break
        for r in c.RULES:
            if (prob, r["id"]) in UNREACHABLE:
                continue
            rest = [x for x in c.RULES if x["id"] != r["id"]]
            hit = any(not _eq(m, exp) and _passes(rest, inp, m) for inp, exp, a in props for m in a)
            total[group] += 1
            found[group] += hit
            details[f"{prob}-{r['id']}"] = {"group": group, "found": hit}
            if group == "gate":
                # 公開題附上說明：改良模式會把漏掉的公開題連同這句話告訴工匠。保留題不附。
                details[f"{prob}-{r['id']}"]["about"] = f"{c.DESCRIPTION} 拿掉的規則是：{r['text']}"
    if found["gate"] < GATE_MIN:
        reasons.append(f"只揭穿 {found['gate']} 個漏洞，門檻是 {GATE_MIN} 個")
    summary = f"漏洞揭穿 {found['gate']}/{total['gate']}（門檻 {GATE_MIN}），保留題 {found['heldout']}/{total['heldout']}"
    return {"passed": not reasons, "reasons": reasons, "summary": summary, "details": details,
            "gate": [found["gate"], total["gate"]], "heldout": [found["heldout"], total["heldout"]]}

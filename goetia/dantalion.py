"""但他林：把口語需求讀成契約草稿，盡量少讓你費神。

流程（第十六輪起）：
1. 把你的需求交給 AI（靈媒可替換，跟馬巴斯用同一套），請它擬兩份讀法，每份附一個參考函式。
2. 每份草稿先過安全檢查（只准用白名單模組，不准開檔或執行字串）才載入；
   參考函式要通過自己那份的規則和範例，站不住的讀法丟掉。
3. 找兩份讀法答案不同的輸入，最多只問你一題 A 或 B；沒分歧就不問。
4. 回答後契約自己補齊。封印前給你看這次的差事、固定咒文一行，和幾組具體的輸入→答案（異象），
   再請凱姆挑漏洞。存成草稿檔，不封印。
"""
import ast
from pathlib import Path

from . import caim, contract
from .andromalius import ALLOWED_IMPORTS, FORBIDDEN_NAMES
from .marbas import extract_code
from .seal import show


def _hypothesis():
    """Hypothesis 的抽樣工具；先關掉本地常數收集，比對結果才不會跟著工具的安裝位置變。"""
    from hypothesis import HealthCheck, given, settings, strategies as st
    from . import sampling
    sampling.pin()
    return HealthCheck, given, settings, st

# 給但他林看的契約格式範例。從原始碼資料夾跑時用 examples/ 裡那份；用 pip 裝的時候用套件裡附的同一份。
_REPO_EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "offering" / "contract.py"
EXAMPLE = _REPO_EXAMPLE if _REPO_EXAMPLE.exists() else Path(__file__).with_name("templates") / "offering_contract.py"


def scan_draft(code: str):
    problems = []
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"Draft syntax error on line {e.lineno}: {e.msg}"]
    allowed = ALLOWED_IMPORTS | {"hypothesis"}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            problems += [f"Line {node.lineno}: unsupported import {m}" for m in mods if m.split(".")[0] not in allowed]
        elif isinstance(node, ast.Name) and (node.id in FORBIDDEN_NAMES or "__" in node.id):
            problems.append(f"Line {node.lineno}: unsupported name {node.id}")
        elif isinstance(node, ast.Attribute) and "__" in node.attr:
            problems.append(f"Line {node.lineno}: access to internal attribute .{node.attr} is not allowed")
    names = {t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    names |= {n.target.id for n in tree.body if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)}
    missing = {"NAME", "SIGNATURE", "DESCRIPTION", "INPUTS", "RULES", "EXAMPLES"} - names
    if missing:
        problems.append(f"Draft is missing: {', '.join(sorted(missing))}")
    return problems + _v1_problems(code, problems)


def _v1_problems(code, already):
    """新但他林檢查（hunters/dantalion_v1.py，由 AI 依封印契約 examples/dantalion 寫成）。
    和舊檢查一起用，兩邊任一擋下就擋下；舊檢查已經擋下時就不再重複。"""
    import importlib.util
    f = Path(__file__).with_name("hunters") / "dantalion_v1.py"
    if already or not f.exists():
        return []
    spec = importlib.util.spec_from_file_location("dantalion_current", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    try:
        found = m.scan_draft(code)
    except Exception as e:
        return [f"Additional static check failed: {type(e).__name__}"]
    return [f"Additional static check: {p}" for p in found]


# ---- 第十六輪：固定咒文、異象、最多一題 ----

DRAFTS = 2


def build_prompt_v2(request: str, drafts: int = DRAFTS) -> str:
    return "\n\n".join([
        "你是但他林，能讀懂人心。下面是一段口語需求，請把它寫成「契約」Python 檔。",
        f"需求：\n{request}",
        f"請寫 {drafts} 份契約，各放在自己的 ```python 程式碼區塊裡。需求有不只一種合理讀法時，"
        "每份照一種讀法寫，讀法要真的不同（例如邊界怎麼算、平手怎麼處理）；需求只有一種讀法時，寫一份就好。",
        "每份契約必須有這些欄位：\n"
        "- NAME、SIGNATURE：函式名稱（英文）與簽名字串，每份都一樣\n"
        "- DESCRIPTION：這次的差事，一兩句白話，寫清楚這份是哪一種讀法\n"
        "- CONJURATION = True：固定咒文（合法輸入不准出錯、同樣輸入答案一樣、不准改動輸入、回傳型別符合簽名）"
        "由工具自動加上，規則裡不要再寫這幾條\n"
        "- INPUTS：dict，每個參數對應一個 hypothesis 的 strategy，只產生合法的輸入，每份都一樣\n"
        "- RULES：這次差事專屬的規則，list，每條是 {'id': 'R1', 'text': 白話規則, 'check': lambda i, o: ...}\n"
        "- EXAMPLES：list，每項是 (輸入 dict, 正確輸出)，至少 3 個\n"
        "- REFERENCE：照這份讀法寫的參考函式，參數和 SIGNATURE 一樣。它只給但他林比對讀法用，工匠看不到",
        "規則要夠完整：除了正確答案，任何別的答案都應該至少違反一條規則。REFERENCE 必須通過自己那份的規則和範例。",
        f"只准引入 hypothesis 和這些模組：{', '.join(sorted(ALLOWED_IMPORTS))}。"
        f"不准用：{', '.join(sorted(FORBIDDEN_NAMES))}。名稱不准含連續兩個底線。",
        "格式範例（另一個題目、只有一份的契約；你的每份還要加 CONJURATION 和 REFERENCE）：\n```python\n"
        + EXAMPLE.read_text(encoding="utf-8") + "```",
    ])


def _load_code(code, stem):
    """從本機暫存資料夾載入（共用資料夾剛寫入的檔案可能要幾秒才看得到）。"""
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="dantalion-")) / f"{stem}.py"
    tmp.write_text(code, encoding="utf-8")
    return contract.load(tmp)


def _blocks(text):
    import re
    found = re.findall(r"```(?:python)?\n(.*?)```", text, re.S)
    return [b.strip() + "\n" for b in found] or [extract_code(text)]


def _self_check(mod, trials=150):
    """REFERENCE 要通過自己那份的範例和規則，不然這份讀法自相矛盾。回傳問題清單。"""
    import copy
    HealthCheck, given, settings, st = _hypothesis()
    ref = getattr(mod, "REFERENCE", None)
    if ref is None:
        return ["Missing REFERENCE function"]
    problems = []
    for inp, exp in mod.EXAMPLES:
        try:
            got = ref(**copy.deepcopy(inp))
        except Exception as e:
            problems.append(f"Example {inp} raised {type(e).__name__}")
            continue
        if got != exp:
            problems.append(f"Example {inp}: got {got!r}, expected {exp!r}")
    bad = []

    @settings(max_examples=trials, derandomize=True, database=None, deadline=None,
              suppress_health_check=list(HealthCheck))
    @given(st.fixed_dictionaries(mod.INPUTS))
    def run(inp):
        if bad:
            return
        try:
            out = ref(**copy.deepcopy(inp))
            broken = [r["id"] for r in mod.RULES if not r["check"](copy.deepcopy(inp), copy.deepcopy(out))]
        except Exception as e:
            bad.append(f"Input {inp} raised {type(e).__name__}")
            return
        if broken:
            bad.append(f"Input {inp} violates rule(s) {', '.join(broken)}")

    run()
    return problems + bad[:1]


def _disagreement(a, b, trials=300):
    """找一個兩份讀法答案不同的輸入，交給 hypothesis 縮到最小。找不到回傳 None。"""
    import copy
    HealthCheck, given, settings, st = _hypothesis()

    class Split(Exception):
        pass

    found = []

    @settings(max_examples=trials, derandomize=True, database=None, deadline=None,
              suppress_health_check=list(HealthCheck))
    @given(st.fixed_dictionaries(a.INPUTS))
    def record(inp):
        try:
            x, y = a.REFERENCE(**copy.deepcopy(inp)), b.REFERENCE(**copy.deepcopy(inp))
        except Exception:
            return
        if x != y:
            found.append((inp, x, y))
            raise Split()

    try:
        record()
    except Split:
        pass
    except BaseException:
        pass
    return found[-1] if found else None


def _likeness(mod, extra=3):
    """但他林的異象：不看整份契約，只看幾組具體的輸入和答案。"""
    import copy
    HealthCheck, given, settings, st = _hypothesis()
    picked = list(mod.EXAMPLES[:4])
    if len(mod.EXAMPLES) > 4:   # 最後一個範例常是你剛回答的那一題，一定要讓你看到
        picked = picked[:3] + [mod.EXAMPLES[-1]]
    shown = [(inp, out, "example") for inp, out in picked]
    seen = {repr(i) for i, _, _ in shown}
    more = []

    @settings(max_examples=40, derandomize=True, database=None, deadline=None,
              suppress_health_check=list(HealthCheck))
    @given(st.fixed_dictionaries(mod.INPUTS))
    def run(inp):
        if len(more) < extra and repr(inp) not in seen:
            try:
                more.append((inp, mod.REFERENCE(**copy.deepcopy(inp)), "computed by the draft's reference function"))
                seen.add(repr(inp))
            except Exception:
                pass

    if getattr(mod, "REFERENCE", None) is not None:
        run()
    return shown + more


def _show_charge(mod):
    from . import conjuration
    print(f"\nContract purpose: {mod.DESCRIPTION}")
    if getattr(mod, "CONJURATION", False):
        print(f"Built-in rules: {conjuration.text()}")
    print(f"\nExample inputs and expected outputs:")
    for inp, out, src in _likeness(mod):
        print(f"  {inp}  →  {out!r} ({src})")
    print(f"\nReview the {len(mod.RULES)} rules in the draft contract before sealing.")


def interview(request: str, medium, out_path, drafts=DRAFTS) -> bool:
    import json
    out_path = Path(out_path)
    print(f"Drafting a contract. Source: {medium.label}")
    codes = _blocks(medium.write(build_prompt_v2(request, drafts)))
    folder = out_path.with_name(out_path.stem + ".drafts")
    folder.mkdir(parents=True, exist_ok=True)
    good = []
    for n, code in enumerate(codes[:3], 1):
        f = folder / f"draft_{n}.py"
        f.write_text(code, encoding="utf-8")
        problems = scan_draft(code)
        if problems:
            print(f"Draft {n} did not pass static checks and was not loaded: {problems[0]}")
            continue
        try:
            mod = _load_code(code, f"draft_{n}")
        except Exception as e:
            print(f"  Draft {n} could not be loaded: {type(e).__name__}")
            continue
        own = _self_check(mod)
        if own:
            print(f"  Draft {n} is inconsistent: {own[0]}")
            continue
        good.append((f, mod))
    if not good:
        print(f"No draft passed the checks. Clarify the requirement and try again.")
        return False
    split = None
    for f, mod in good[1:]:
        split = _disagreement(good[0][1], mod)
        if split:
            split = (good[0][0], f) + split
            break
    ask = out_path.with_name(out_path.stem + ".ask.json")
    if split is None:
        print(f"\nAll {len(good)} drafts agree on the checked inputs. No clarification is needed.")
        if ask.exists():
            ask.unlink()
        return finalize(out_path, good[0][0])
    fa, fb, inp, xa, xb = split
    rel = lambda f: str(Path(f).relative_to(out_path.parent))  # 只記相對於草稿的位置，換資料夾也能回答
    ask.write_text(json.dumps({"A": rel(fa), "B": rel(fb), "input": repr(inp), "a": repr(xa), "b": repr(xb)},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nOne clarification is needed:")
    print(f"  Input: {inp}")
    print(f"  A: {xa!r}")
    print(f"  B: {xb!r}")
    import sys
    if sys.stdin.isatty():
        pick = input("Choose A or B: ").strip().upper()
        if pick in ("A", "B"):
            return choose(out_path, pick)
    print(f"Run solomon choose {out_path} A (or use B).")
    return True


def choose(out_path, pick) -> bool:
    """收下 A 或 B，把那一題寫進範例，把契約補齊。"""
    import ast as _ast
    import json
    out_path = Path(out_path)
    ask = out_path.with_name(out_path.stem + ".ask.json")
    data = json.loads(ask.read_text(encoding="utf-8"))
    pick = pick.strip().upper()
    if pick not in ("A", "B"):
        print("Choose A or B.")
        return False
    chosen = out_path.parent / data[pick]
    answer = _ast.literal_eval(data["a" if pick == "A" else "b"])
    inp = _ast.literal_eval(data["input"])
    code = chosen.read_text(encoding="utf-8")
    code += f"\n# Selected answer: {pick}\nEXAMPLES = EXAMPLES + [({inp!r}, {answer!r})]\n"
    chosen.write_text(code, encoding="utf-8")
    ask.unlink()
    return finalize(out_path, chosen)


def finalize(out_path, draft) -> bool:
    from .seal import report_audit
    out_path = Path(out_path)
    code = Path(draft).read_text(encoding="utf-8")
    problems = scan_draft(code)
    if problems:
        print(f"The updated draft did not pass static checks: {problems[0]}")
        return False
    out_path.write_text(code, encoding="utf-8")
    mod = _load_code(code, out_path.stem)
    own = _self_check(mod)
    if own:
        print(f"After applying your answer, the reference function does not match the examples: {own[0]}")
        return False
    _show_charge(mod)
    consistent = report_audit(mod)
    print(f"\nUnsealed draft saved to {out_path}. Review it before running solomon seal.")
    return consistent

"""但他林：把口語需求讀成契約草稿，再用白話攤開給人看。

流程：
1. 把你的需求和契約格式交給 AI（靈媒可替換，跟馬巴斯用同一套）。
2. AI 交回一份契約草稿（Python 檔），外加它不確定、自己先假設的地方（QUESTIONS）。
3. 草稿先過安全檢查（只准用白名單模組，不准開檔或執行字串），才會載入。
4. 用白話列出規則、範例、AI 的假設，再請凱姆挑漏洞。
5. 存成草稿檔，不封印。要不要改、要不要封，由你決定。
"""
import ast
from pathlib import Path

from . import caim, contract
from .andromalius import ALLOWED_IMPORTS, FORBIDDEN_NAMES
from .grimoire import tag
from .marbas import extract_code
from .seal import show

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "offering" / "contract.py"


def build_prompt(request: str) -> str:
    return "\n\n".join([
        "你是但他林，能讀懂人心。下面是一段口語需求，請把它寫成一份「契約」Python 檔。",
        f"需求：\n{request}",
        "契約檔必須有這些欄位：\n"
        "- NAME：函式名稱（英文）\n"
        "- SIGNATURE：函式簽名字串\n"
        "- DESCRIPTION：一兩句白話說明函式做什麼、輸入的範圍\n"
        "- INPUTS：dict，每個參數對應一個 hypothesis 的 strategy，只產生合法的輸入\n"
        "- RULES：list，每條是 {'id': 'R1', 'text': 白話規則, 'check': lambda i, o: ...}，"
        "i 是輸入 dict，o 是函式的輸出；規則要寫成『不管輸入是什麼都必須成立』的性質\n"
        "- EXAMPLES：list，每項是 (輸入 dict, 正確輸出)，至少 3 個，涵蓋邊界情況\n"
        "- QUESTIONS：list of str，需求裡沒說清楚、你自己先假設的地方，每項一句白話，"
        "寫成可以用『是／否』或『選一個』回答的問題",
        "規則要夠完整：除了範例裡的答案，任何別的答案都應該至少違反一條規則。",
        f"只准引入 hypothesis 和這些模組：{', '.join(sorted(ALLOWED_IMPORTS))}。"
        f"不准用：{', '.join(sorted(FORBIDDEN_NAMES))}。名稱不准含連續兩個底線。",
        "格式範例（另一個題目的契約）：\n```python\n" + EXAMPLE.read_text(encoding="utf-8") + "```",
        "只回傳一個 ```python 程式碼區塊。",
    ])


def scan_draft(code: str):
    problems = []
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"草稿有語法錯誤：第 {e.lineno} 行 {e.msg}"]
    allowed = ALLOWED_IMPORTS | {"hypothesis"}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            problems += [f"第 {node.lineno} 行引入了不允許的模組 {m}" for m in mods if m.split(".")[0] not in allowed]
        elif isinstance(node, ast.Name) and (node.id in FORBIDDEN_NAMES or "__" in node.id):
            problems.append(f"第 {node.lineno} 行用了不允許的名稱 {node.id}")
        elif isinstance(node, ast.Attribute) and "__" in node.attr:
            problems.append(f"第 {node.lineno} 行碰了內部機關 .{node.attr}")
    names = {t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    names |= {n.target.id for n in tree.body if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)}
    missing = {"NAME", "SIGNATURE", "DESCRIPTION", "INPUTS", "RULES", "EXAMPLES"} - names
    if missing:
        problems.append(f"草稿缺少欄位：{', '.join(sorted(missing))}")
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
        return [f"（新檢查）檢查時出錯 {type(e).__name__}，保守起見擋下"]
    return [f"（新檢查）{p}" for p in found]


def interview(request: str, medium, out_path) -> bool:
    out_path = Path(out_path)
    print(f"{tag('dantalion')} 我來讀你的心思……（AI 來源：{medium.label}）")
    code = extract_code(medium.write(build_prompt(request)))
    problems = scan_draft(code)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if problems:
        bad = out_path.with_name(out_path.stem + ".rejected.py")
        bad.write_text(code, encoding="utf-8")
        print(f"{tag('andromalius')} 草稿沒通過安全檢查，沒有載入：")
        for p in problems:
            print(f"   · {p}")
        print(f"原稿留在 {bad.name}，可以叫但他林重寫。")
        return False
    out_path.write_text(code, encoding="utf-8")
    mod = contract.load(out_path)
    show(mod)
    qs = getattr(mod, "QUESTIONS", [])
    if qs:
        print(f"\n{tag('dantalion')} 這些地方你沒說清楚，我先這樣假設了，請確認：")
        for n, q in enumerate(qs, 1):
            print(f"  {n}. {q}")
    from .seal import report_audit
    consistent = report_audit(mod)
    print(f"\n草稿存在 {out_path}（還沒封印）。")
    print("下一步：讀過規則、範例和上面的問題，要改就直接改檔案或重跑但他林；"
          "滿意了再用 seal 封印。")
    return consistent

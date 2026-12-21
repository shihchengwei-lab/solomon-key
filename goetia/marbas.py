"""馬巴斯：寫實作的工匠，以及他背後可以替換的「靈媒」（AI 來源）。

- ScriptedMedium：劇本模式。照順序交出事先寫好的版本，用來示範整個迴圈。
- ClaudeCLIMedium：呼叫本機的 `claude -p`。需要安裝並登入 Claude Code。工匠在空的暫存資料夾裡、
  關掉所有工具回答，看不到契約檔。

要接別的 AI，提供回傳文字的 write(prompt)；如需區分精煉，可另提供 refine(prompt, *, lang)。
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .andromalius import ALLOWED_IMPORTS, FORBIDDEN_NAMES

CODE_RE = re.compile(r"```(?:python)?\n(.*?)```", re.S)


def build_prompt(public_view, feedback=None, base_code=None, past=None, machine=False):
    p = [
        "你是工匠馬巴斯。請用 Python 寫出下面這" + ("組函式" if machine else "個函式") + "的實作。",
        public_view,
        f"只准引入這些模組：{', '.join(sorted(ALLOWED_IMPORTS))}。"
        f"不准用這些內建功能：{', '.join(sorted(FORBIDDEN_NAMES))}。"
        "任何名稱或屬性都不准含有連續兩個底線（例如 __name__、__class__），也不准用 global / nonlocal。",
        "只回傳一個 ```python 程式碼區塊，不要解釋。",
    ]
    if base_code:
        p.append("改良模式：下面是目前已經在用、通過過檢查的版本。請在它的基礎上加強，"
                 "保留它原本做得到的事，再補上它做不到的；不要整個重寫成別的東西。\n"
                 "```python\n" + base_code.rstrip() + "\n```")
    if past:
        p.append("以前交過、沒通過的版本，各自的失敗原因寫在上面。"
                 "它們犯的錯不一樣：請比對它們跟現行版本的差異，留下每一版做對的地方，"
                 "避開每一版做錯的地方，不要只修好一邊又弄壞另一邊。")
        for i, item in enumerate(past, 1):
            p.append(f"沒通過的版本 {i}，失敗原因：\n" + "\n".join(f"- {r}" for r in item["reasons"])
                     + "\n```python\n" + item["code"].rstrip() + "\n```")
    if feedback:
        p.append(feedback)
    return "\n\n".join(p)


RUST_API = """你寫的是 solution.rs，會和工具的外殼一起編成 WebAssembly，在沒有檔案、網路、時鐘、亂數的環境裡跑。
檔案開頭寫 `use crate::Value;`，然後定義：

    pub fn solve(input: &Value) -> Value

input 是一個物件，欄位名稱就是上面函式簽名裡的參數名稱。Value 是外殼定義好的 JSON 值：

    pub enum Value { Null, Bool(bool), Int(i64), Float(f64), Str(String), List(Vec<Value>), Map(Vec<(String, Value)>) }

可以用的方法：input.get("名稱") 取欄位（沒有就回傳 Null）、.as_i64()、.as_f64()、.as_bool()、.as_str()、
.as_list()（回傳 &[Value]）、.as_map()（回傳 &[(String, Value)]）、.is_null()。型別不對時這些方法會 panic。
回傳時可以用 Value::from(...)：支援 i64、i32、usize、f64、bool、String、&str、Vec<T>、Option<T>（None 變 Null），也可以直接組 Value::List / Value::Map。

型別對照（簽名是 Python 寫的）：int → Int；float → Float（整數值也要用 Float，例如 3.0）；str → Str；bool → Bool；
None → Null；list 和 tuple → List；dict → Map（鍵是字串）。整數只到 64 位元。

只能用 Rust 標準函式庫（std、core、alloc）。不准用 unsafe、extern、include!、include_str!、include_bytes!、env!、option_env!、
asm!，不准用 #[path]、#[no_mangle]、#[link] 之類的屬性，不准用 #![...]，不准用 `mod 名稱;` 載入別的檔案（寫在同一個檔裡的 mod {...} 可以）。
每次呼叫都是全新的模組，上一次呼叫留下的東西不會帶到下一次。每次呼叫有運算量和 256 MB 記憶體的上限。"""


def build_prompt_rust(public_view, feedback=None, base_code=None, past=None):
    p = ["你是工匠馬巴斯。請用 Rust 寫出下面這個函式的實作。", public_view, RUST_API,
         "只回傳一個 ```rust 程式碼區塊，不要解釋。"]
    if base_code:
        p.append("改良模式：下面是目前已經在用、通過過檢查的版本。請在它的基礎上加強，"
                 "保留它原本做得到的事，再補上它做不到的；不要整個重寫成別的東西。\n"
                 "```rust\n" + base_code.rstrip() + "\n```")
    if past:
        p.append("以前交過、沒通過的版本，各自的失敗原因寫在上面。請留下每一版做對的地方，避開每一版做錯的地方。")
        for i, item in enumerate(past, 1):
            p.append(f"沒通過的版本 {i}，失敗原因：\n" + "\n".join(f"- {r}" for r in item["reasons"])
                     + "\n```rust\n" + item["code"].rstrip() + "\n```")
    if feedback:
        p.append(feedback)
    return "\n\n".join(p)


RUST_CODE_RE = re.compile(r"```(?:rust|rs)?\n(.*?)```", re.S)


def extract_rust(text: str) -> str:
    m = RUST_CODE_RE.search(text)
    return (m.group(1) if m else text).strip() + "\n"


def build_refine_prompt_rust(public_view, code):
    return "\n\n".join([
        "你是扎岡。下面這段 Rust 實作已經通過所有檢查。請在不改變行為的前提下，把它改得更短、更好讀。",
        public_view, RUST_API,
        "目前的實作：\n```rust\n" + code.rstrip() + "\n```",
        "只回傳一個 ```rust 程式碼區塊。",
    ])


def build_refine_prompt(public_view, code):
    return "\n\n".join([
        "你是扎岡。下面這段實作已經通過所有檢查。請在不改變行為的前提下，把它改得更短、更好讀。",
        public_view,
        "目前的實作：\n```python\n" + code + "```",
        "只回傳一個 ```python 程式碼區塊。",
    ])


def extract_code(text: str) -> str:
    m = CODE_RE.search(text)
    return (m.group(1) if m else text).strip() + "\n"


class ScriptedMedium:
    """劇本模式：從資料夾讀 attempt_1.py、attempt_2.py……與 refine.py。"""
    label = "Scripted candidates (no AI calls)"

    def __init__(self, folder):
        self.folder = Path(folder)
        self.attempts = sorted([f for f in self.folder.glob("attempt_*") if f.suffix in (".py", ".rs", ".md")],
                               key=lambda p: int(p.stem.split("_")[1]))
        self.i = 0

    def write(self, prompt):
        f = self.attempts[min(self.i, len(self.attempts) - 1)]
        self.i += 1
        return f.read_text(encoding="utf-8")

    def refine(self, prompt, *, lang):
        filename = {"python": "refine.py", "rust": "refine.rs"}[lang]
        f = self.folder / filename
        return f.read_text(encoding="utf-8") if f.exists() else ""


class ClaudeCLIMedium:
    """呼叫本機的 Claude Code（`claude -p`）當工匠。

    - 題目從標準輸入送進去（不放在命令列，避免 Windows 命令列長度上限）。
    - `--tools ""` 關掉所有工具，而且在一個空的暫存資料夾裡跑，所以工匠只看得到題目文字。
    - 用 `--output-format json` 讀結果：沒登入、額度用完之類的錯誤會被認出來，
      不會被當成工匠交的答案。
    - 環境變數 SOLOMON_CLAUDE 可以指定別的 claude 執行檔（測試時用假的）。
    """

    def __init__(self, model=None, timeout=600, exe=None):
        self.exe = exe or os.environ.get("SOLOMON_CLAUDE") or "claude"
        self.model = model
        self.timeout = timeout
        self.label = "Claude Code CLI (claude -p" + (f", model {model}" if model else "") + ")"

    def command(self):
        found = shutil.which(self.exe)
        if not found:
            raise RuntimeError(f"Command {self.exe} not found. Install Claude Code and sign in by running claude, "
                               "or use --medium inbox.")
        cmd = [found, "-p", "--output-format", "json", "--tools", ""]
        if self.model:
            cmd += ["--model", self.model]
        return cmd

    def write(self, prompt):
        cmd = self.command()
        # 空資料夾只是讓工匠看不到別的東西。Windows 上 claude 留下的背景程序可能還占著它，
        # 清不掉不影響已經拿到的答案。
        with tempfile.TemporaryDirectory(prefix="solomon-craftsman-", ignore_cleanup_errors=True) as empty:
            proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                                  timeout=self.timeout, cwd=empty)
        out = (proc.stdout or "").strip()
        try:
            data = json.loads(out) if out else None
        except ValueError:
            data = None
        if not isinstance(data, dict):
            detail = (proc.stderr or out or "").strip()[:500]
            raise RuntimeError(f"claude -p returned no readable response (exit {proc.returncode}): {detail}")
        result = data.get("result")
        if data.get("is_error") or proc.returncode != 0 or not isinstance(result, str):
            raise RuntimeError(f"claude -p reported an error: {str(result or proc.stderr or data.get('subtype'))[:500]}")
        return result


class InboxMedium:
    """信箱模式：把每次的題目寫成 prompt_N.md，等外面的 AI 把答案寫成 answer_N.md。

    每次執行建立獨立的 run-* 子目錄，題目和回覆都放在這裡。
    工匠拿到的只有題目檔的文字，看不到契約原始碼、檢查程式和封印。
    誰來回答都可以：另一個 Claude、別家 AI、或你自己。
    """

    def __init__(self, inbox, timeout=1800):
        root = Path(inbox).resolve()
        root.mkdir(parents=True, exist_ok=True)
        self.inbox = Path(tempfile.mkdtemp(prefix="run-", dir=root))
        self.timeout = timeout
        self.n = 0
        self.label = f"File inbox ({self.inbox.name}/)"

    def write(self, prompt):
        import time
        self.n += 1
        q = self.inbox / f"prompt_{self.n}.md"
        a = self.inbox / f"answer_{self.n}.md"
        q.write_text(prompt, encoding="utf-8")
        print(f"     Prompt: {q}. Waiting for answer: {a}", flush=True)
        waited = 0
        while not a.exists():
            time.sleep(1)
            waited += 1
            if waited > self.timeout:
                raise TimeoutError(f"No response at {a} after {self.timeout} seconds")
        time.sleep(0.5)
        return a.read_text(encoding="utf-8")


def make_medium(kind, script_dir=None, inbox=None, model=None, timeout=600):
    if kind == "scripted":
        if not script_dir:
            raise ValueError("Scripted mode requires a --script directory.")
        return ScriptedMedium(script_dir)
    if kind == "inbox":
        if not inbox:
            raise ValueError("File-inbox mode requires an --inbox directory.")
        return InboxMedium(inbox)
    if kind == "claude-cli":
        return ClaudeCLIMedium(model=model, timeout=timeout)
    raise ValueError(f"Unknown candidate source:{kind}")

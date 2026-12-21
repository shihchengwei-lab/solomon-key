"""讀取契約檔與計算封印指紋。"""
from dataclasses import dataclass
from functools import cached_property
import hashlib
import importlib.util
import json
import os
from pathlib import Path


def load(path, source=None):
    """載入契約檔。給了 source 就執行那份位元組（仍以 path 當作它的檔名），不再讀檔。"""
    path = Path(path).resolve()
    spec = importlib.util.spec_from_file_location(f"contract_{path.stem}", path)
    mod = importlib.util.module_from_spec(spec)
    if source is None:
        spec.loader.exec_module(mod)
    else:
        exec(compile(source, str(path), "exec"), mod.__dict__)
    if getattr(mod, "KIND", None) == "machine":
        from . import machine
        fields = machine.FIELDS + (machine.FRAMED_FIELDS if getattr(mod, "FRAME", None) is not None else ())
    else:
        fields = ("NAME", "SIGNATURE", "DESCRIPTION", "RULES", "INPUTS", "EXAMPLES")
    for field in fields:
        if not hasattr(mod, field):
            raise ValueError(f"Contract is missing {field}")
    if getattr(mod, "KIND", None) == "machine":
        machine.validate_finite_examples(mod)
    return mod


def relative(path) -> str:
    """紀錄裡寫的路徑：相對於專案根目錄、一律用正斜線，換台電腦或換作業系統寫出來都一樣。
    不在專案裡的檔案只記檔名。"""
    p, root = Path(path).resolve(), Path(__file__).resolve().parents[1]
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        return p.name


def fingerprint(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def seal_path(path) -> Path:
    p = Path(path)
    return p.with_suffix(".seal.json")


def read_seal(path):
    sp = seal_path(path)
    if not sp.exists():
        return None
    return json.loads(sp.read_text(encoding="utf-8"))


class NotSealed(Exception):
    """契約沒有封印，或內容已經和封印對不上。訊息是給人看的原因；changed 分辨是哪一種。"""

    def __init__(self, message, changed):
        super().__init__(message)
        self.changed = changed


@dataclass(frozen=True)
class Sealed:
    """內容和封印對得上的契約。判題只收這個，所以沒封印或被改過的契約進不了判題。

    source 是驗過的那份位元組：判的是它，不是之後檔案變成的樣子。用 open_sealed 取得。
    """
    path: Path
    source: bytes
    seal: dict

    def __post_init__(self):
        if hashlib.sha256(self.source).hexdigest() != self.seal.get("sha256"):
            raise NotSealed("Contract changed after sealing. Review the changes before sealing it again.", True)

    @cached_property
    def module(self):
        return load(self.path, self.source)


def open_sealed(path) -> Sealed:
    path = Path(path).resolve()
    seal = read_seal(path)
    if seal is None:
        raise NotSealed("Contract is not sealed. Review it, then run solomon seal <contract.py>.", False)
    return Sealed(path, path.read_bytes(), seal)


def public_view(mod) -> str:
    """給工匠看的契約：只有文字，沒有檢查程式。"""
    if getattr(mod, "KIND", None) == "machine":
        from . import machine
        return machine.public_view(mod)
    lines = [f"Function signature: {mod.SIGNATURE}", f"Purpose: {mod.DESCRIPTION}", "Rules:"]
    for r in mod.RULES:
        lines.append(f"  {r['id']}. {r['text']}")
    if getattr(mod, "CONJURATION", False):
        from . import conjuration
        lines.append("Built-in rules: " + conjuration.text())
    lines.append("Examples (input → expected output):")
    for inp, out in mod.EXAMPLES:
        lines.append(f"  {inp} → {out!r}")
    if getattr(mod, "BENCHMARK_TEXT", None):
        lines.append("Additional benchmark (cases are not shown):")
        lines.append("  " + mod.BENCHMARK_TEXT)
    return "\n".join(lines)


def make_readonly(path):
    os.chmod(path, 0o444)


def make_writable(path):
    os.chmod(path, 0o644)

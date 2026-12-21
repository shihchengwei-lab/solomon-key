"""讀取契約檔與計算封印指紋。"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path


def load(path):
    path = Path(path).resolve()
    spec = importlib.util.spec_from_file_location(f"contract_{path.stem}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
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

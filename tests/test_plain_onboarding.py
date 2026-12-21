import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

import solomon
from goetia import mcp_tools

ROOT = Path(__file__).resolve().parents[1]
NURSERY = ROOT / "examples" / "deep_trial"
HAN = re.compile(r"[\u3400-\u9fff]")


def run_cli(tmp_path, *args):
    return subprocess.run(
        [sys.executable, str(ROOT / "solomon.py"), *args], cwd=tmp_path,
        capture_output=True, text=True, encoding="utf-8", timeout=45,
    )


@pytest.mark.parametrize("command", ["json", "diagnostic", "summon"])
def test_redirected_cli_preserves_authored_text(tmp_path, monkeypatch, command):
    # Exercise Windows-style redirected streams even on Ubuntu CI.
    monkeypatch.setenv("PYTHONIOENCODING", "cp936:strict")
    example = ROOT / "examples" / "offering"
    for name in ("contract.py", "contract.seal.json"):
        shutil.copyfile(example / name, tmp_path / name)
    (tmp_path / "attempt_1.py").write_text(
        "def split_offering(total, temples): return []\n", encoding="utf-8"
    )
    text = "每間廟都要有一份"
    if command == "summon":
        run = run_cli(tmp_path, "summon", "contract.py", "--medium", "scripted",
                      "--script", ".", "--max-attempts", "1", "--trials", "1")
        assert run.returncode == 1 and "✗" in run.stdout and text in run.stdout
        log = next((tmp_path / "runs").glob("*/log.json"))
        attempt = json.loads(log.read_text(encoding="utf-8"))["attempts"][0]
        assert not attempt["verdict"]["passed"]
        assert text in attempt["trial"]["rules"][0]["text"]
    else:
        flags = ["--json"] if command == "json" else []
        run = run_cli(tmp_path, "judge", "contract.py", "attempt_1.py", "--trials", "1", *flags)
        assert run.returncode == 1
        if flags:
            report = json.loads(run.stdout)
            assert report["exit_code"] == 1 and text in report["trial"]["rules"][0]["text"]
        else:
            assert text in run.stderr


def test_terminal_keeps_its_codec_and_escapes_unsupported_text(monkeypatch):
    class Terminal(io.BytesIO):
        def isatty(self):
            return True

    buffer = Terminal()
    terminal = io.TextIOWrapper(buffer, encoding="ascii", errors="strict")
    monkeypatch.setattr(sys, "stdout", terminal)
    monkeypatch.setattr(sys, "stderr", terminal)
    monkeypatch.setattr(sys, "argv", ["solomon", "grimoire"])
    solomon.main()
    terminal.flush()
    assert terminal.encoding == "ascii"
    assert b"\\u" in buffer.getvalue()


def test_cli_and_mcp_use_the_same_operational_terms(tmp_path):
    shutil.copyfile(NURSERY / "contract.py", tmp_path / "contract.py")
    fixed = (NURSERY / "answer_1.py").read_text(encoding="utf-8")
    wrong = fixed.replace('state["donated"] >= 4', 'state["donated"] >= 5')
    (tmp_path / "wrong.py").write_text(wrong, encoding="utf-8")
    help_out = run_cli(tmp_path, "--help")
    unsealed = run_cli(tmp_path, "judge", "contract.py", "wrong.py", "--json")
    sealed = run_cli(tmp_path, "seal", "contract.py", "--yes")
    rejected = run_cli(tmp_path, "judge", "contract.py", "wrong.py", "--deep", "--trials", "12", "--json")
    assert (help_out.returncode, unsealed.returncode, sealed.returncode, rejected.returncode) == (0, 1, 0, 1)
    assert "Check a contract" in help_out.stdout
    assert "Contract is not sealed" in json.loads(unsealed.stdout)["verdict"]["reasons"][0]
    report = json.loads(rejected.stdout)
    assert set(report) == {"trial", "verdict", "baseline_passed", "exit_code"}
    assert report["baseline_passed"]
    assert "Counterexample" in report["verdict"]["reasons"][0]
    hit = next(rule["counterexample"]["input"] for rule in report["trial"]["rules"] if not rule["ok"])
    assert len(hit["ops"]) == 25

    (tmp_path / "counterexamples.json").write_text(json.dumps({"inputs": [repr(hit)]}), encoding="utf-8")
    passed, replay = mcp_tools.judge(tmp_path, "contract.py", wrong, trials=12)
    assert not passed
    assert "Counterexample" in replay
    assert "Contract seal: Sealed" in mcp_tools.describe(tmp_path, "contract.py")
    assert not HAN.search(mcp_tools.describe(tmp_path, "contract.py"))
    for output in (help_out.stdout, unsealed.stdout, sealed.stdout, rejected.stdout, replay):
        assert not HAN.search(output), output

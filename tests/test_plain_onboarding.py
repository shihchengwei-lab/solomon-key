import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

import solomon
from goetia import judge_cli, mcp_tools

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


class Terminal(io.BytesIO):
    def isatty(self):
        return True


@pytest.mark.parametrize("encoding", ["utf-8", "utf8", "UTF-8", "cp65001"])
def test_utf8_terminal_shows_original_json_text(monkeypatch, encoding):
    text = "café 臺灣 🌏"
    terminal = io.TextIOWrapper(Terminal(), encoding=encoding)
    monkeypatch.setattr(sys, "stdout", terminal)
    monkeypatch.setattr(sys, "stderr", io.StringIO())
    monkeypatch.setattr(sys, "argv", ["solomon", "judge", "c.py", "f.py", "--json"])
    report = {"exit_code": 0, "text": text}
    monkeypatch.setattr(judge_cli, "judge_file", lambda *args, **kwargs: report)
    with pytest.raises(SystemExit) as exit_info:
        solomon.main()
    terminal.flush()
    raw = terminal.buffer.getvalue()
    assert exit_info.value.code == 0 and json.loads(raw) == report
    assert text.encode("utf-8") in raw


@pytest.mark.parametrize("encoding", ["ascii", "cp936", "cp950"])
@pytest.mark.parametrize("stdout_is_terminal", [True, False])
@pytest.mark.parametrize("command, code", [("judge", 0), ("deep-trial", 1), ("judge", 2)])
def test_mixed_streams_preserve_json(monkeypatch, encoding, stdout_is_terminal, command, code):
    text = "café 臺灣 🌏"
    terminal = io.TextIOWrapper(Terminal(), encoding=encoding, errors="strict")
    pipe = io.TextIOWrapper(io.BytesIO(), encoding=encoding, errors="strict")
    stdout, stderr = (terminal, pipe) if stdout_is_terminal else (pipe, terminal)
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(sys, "stderr", stderr)
    monkeypatch.setattr(sys, "argv", ["solomon", command, "c.py", "f.py", "--json"])

    def judge(*args, **kwargs):
        print(text, file=sys.stderr)
        if code == 2:
            raise ValueError(text)
        return {"exit_code": code, "text": text}

    monkeypatch.setattr(judge_cli, "judge_file", judge)
    with pytest.raises(SystemExit) as exit_info:
        solomon.main()
    stdout.flush()
    stderr.flush()
    assert terminal.encoding == encoding and pipe.encoding == "utf-8"
    report = json.loads(stdout.buffer.getvalue().decode(stdout.encoding))
    assert report["exit_code"] == exit_info.value.code == code
    assert report["error" if code == 2 else "text"] == text
    assert text.encode("utf-8") in pipe.buffer.getvalue()
    expected = text.encode(stderr.encoding, errors="backslashreplace")
    assert stderr.buffer.getvalue().rstrip() == expected


def test_terminal_keeps_its_codec_and_escapes_unsupported_text(monkeypatch):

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


def test_static_check_reasons_are_plain_english():
    # Every reason below can reach a verdict, a run report, or MCP output.
    import importlib.util
    from goetia import andromalius

    malformed = ["def f(x)\n    return x\n", "def f(x):\nreturn x\n", "def f(:\n", "def f(x):\n  return 'a\n",
                 "def f(x):\n    return (x\n", "def f(x):\n    return x +\n", "class A\n", "for x y:\n pass\n",
                 "def f(x):\n        return x\n  y=1\n", "def f(x): return x \\ 1\n", "def f(x):\n return x $ 1\n",
                 "else:\n pass\n", "x = 1\n", ""]
    cases = [p.read_text(encoding="utf-8") for p in sorted((ROOT / "examples").glob("andromalius*/bench*/*.py"))]
    assert len(cases) > 200
    reasons = [r for code in cases + malformed for name in ("f", "solve") for r in andromalius.scan_code(code, name)]
    assert any(r.startswith("(extended)") for r in reasons)
    for path in sorted((ROOT / "goetia" / "hunters").glob("andromalius_v*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        hunter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hunter)
        reasons += [r for code in cases + malformed for r in hunter.scan_code(code, "f")]
        reasons += hunter.scan_code(None, None)
    reasons += andromalius.scan_rust(
        "#![no_std]\n/* a /* b */ */\nmod other;\n#[no_mangle]\nextern \"C\" { fn f(); }\n"
        "fn g() { unsafe { asm!(\"\") }; include!(\"x\"); include_str!(\"x\"); include_bytes!(\"x\"); "
        "env!(\"X\"); option_env!(\"X\"); global_asm!(\"\"); }\n")
    reasons += andromalius.check_build({"deps": ["lib.rs", "other.rs"], "env": ["HOME"], "wasm": "missing.wasm"})
    assert len(reasons) > 500
    mixed = sorted({r for r in reasons if HAN.search(r)})
    assert not mixed, mixed[:5]

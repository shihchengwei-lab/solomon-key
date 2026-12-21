"""Exit 1 means a completed judgment rejected something. Everything else that goes wrong exits 2."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

import solomon
from goetia import judge_cli, marbas

ROOT = Path(__file__).resolve().parents[1]
OFFERING = ROOT / "examples" / "offering"


def run_cli(tmp_path, *args, **env):
    return subprocess.run(
        [sys.executable, str(ROOT / "solomon.py"), *args], cwd=tmp_path, env={**os.environ, **env},
        capture_output=True, text=True, encoding="utf-8", timeout=45,
    )


def sealed_contract(tmp_path):
    for name in ("contract.py", "contract.seal.json"):
        shutil.copyfile(OFFERING / name, tmp_path / name)
    return tmp_path / "contract.py"


@pytest.mark.parametrize("args, message", [
    (("summon", "contract.py"), "Scripted mode requires a --script directory."),
    (("interview", "a request", "--out", "draft.py"), "File-inbox mode requires an --inbox directory."),
    (("judge", "contract.py", "missing.py"), "missing.py"),
    (("audit", "missing.py"), "missing.py"),
])
def test_setup_mistakes_exit_2_with_one_line(tmp_path, args, message):
    sealed_contract(tmp_path)
    run = run_cli(tmp_path, *args)
    assert run.returncode == 2, run.stderr
    assert message in run.stderr and "Traceback" not in run.stderr
    assert len(run.stderr.strip().splitlines()) == 1


def test_inbox_timeout_is_not_a_rejected_candidate(tmp_path, monkeypatch, capsys):
    contract = sealed_contract(tmp_path)

    class Silent:
        label = "silent inbox"

        def write(self, prompt):
            return marbas.InboxMedium.write(self, prompt)

    silent = Silent()
    silent.inbox, silent.timeout, silent.n = tmp_path, 0, 0
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    monkeypatch.setattr(marbas, "make_medium", lambda *args: silent)
    monkeypatch.setattr(sys, "argv", ["solomon", "summon", str(contract), "--medium", "inbox",
                                      "--inbox", str(tmp_path), "--max-attempts", "1"])
    with pytest.raises(SystemExit) as exit_info:
        solomon.main()
    assert exit_info.value.code == 2
    assert "No response at" in capsys.readouterr().err


@pytest.mark.parametrize("as_json", [True, False])
def test_unexpected_error_exits_2_and_names_its_type(monkeypatch, capsys, as_json):
    def broken(*args, **kwargs):
        raise KeyError("missing field")

    monkeypatch.setattr(judge_cli, "judge_file", broken)
    monkeypatch.setattr(sys, "argv", ["solomon", "judge", "c.py", "f.py"] + (["--json"] if as_json else []))
    with pytest.raises(SystemExit) as exit_info:
        solomon.main()
    out, err = capsys.readouterr()
    assert exit_info.value.code == 2
    if as_json:
        report = json.loads(out)
        assert report["exit_code"] == 2 and "KeyError" in report["error"] and not err
    else:
        assert "KeyError" in err and "Traceback" not in err and not out


def test_debug_switch_adds_the_traceback_without_changing_the_exit_code(tmp_path):
    run = run_cli(tmp_path, "summon", "contract.py", SOLOMON_DEBUG="1")
    assert run.returncode == 2
    assert "Traceback" in run.stderr and "Scripted mode requires" in run.stderr

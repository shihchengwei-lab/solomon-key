"""The audit stops a rule check that hangs or dies, on every platform, and keeps auditing."""
from pathlib import Path
import subprocess
import sys
import time

import pytest

from goetia import caim, contract

ROOT = Path(__file__).resolve().parents[1]

CONTRACT = '''
from hypothesis import strategies as st
{prelude}
NAME = "f"
SIGNATURE = "def f(x: int) -> int"
DESCRIPTION = "return x"
INPUTS = {{"x": st.integers()}}
EXAMPLES = [({{"x": 1}}, {expected})]


def _check(i, o):
    {body}
    return True


RULES = [{{"id": "R1", "text": "anything goes", "check": _check}}]
'''


def write(tmp_path, body, expected="1", prelude=""):
    path = tmp_path / "contract.py"
    path.write_text(CONTRACT.format(body=body, expected=expected, prelude=prelude), encoding="utf-8")
    return path


@pytest.mark.parametrize("body", [
    "while o == 2: pass",
    "import os\n    if o == 2: os._exit(3)",
    "if o == 2: raise SystemExit(3)",
])
def test_a_check_that_hangs_or_dies_rejects_only_its_own_proposal(tmp_path, body):
    started = time.monotonic()
    conflicts, gaps = caim.audit(contract.load(write(tmp_path, body)))
    proposals = [m for _inp, _expected, m in gaps]
    assert conflicts == []
    assert 0 in proposals and 2 not in proposals
    assert time.monotonic() - started < 60


def test_cli_audit_returns_when_a_rule_never_does(tmp_path):
    write(tmp_path, "while o == 2: pass")
    run = subprocess.run([sys.executable, str(ROOT / "solomon.py"), "audit", "contract.py"], cwd=tmp_path,
                         capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert run.returncode == 0, run.stderr
    assert "0 also passes every rule" in run.stdout and "2 also passes" not in run.stdout


def test_a_hanging_check_on_the_example_itself_is_a_conflict(tmp_path):
    conflicts, gaps = caim.audit(contract.load(write(tmp_path, "while o == 1: pass")))
    assert [broken for _inp, _expected, broken in conflicts] == [["R1"]] and gaps == []


def test_contract_output_stays_off_the_callers_stdout(tmp_path, capfd):
    caim.audit(contract.load(write(tmp_path, "print('from the rule')", prelude="print('from the contract')")))
    out = capfd.readouterr().out
    assert out.count("from the contract") == 1 and "from the rule" not in out


def test_a_value_that_cannot_be_sent_is_an_error_not_a_guess(tmp_path):
    path = write(tmp_path, "pass", expected="Local()", prelude="class Local:\n    pass\n")
    with pytest.raises(ValueError, match="cannot send a value"):
        caim.audit(contract.load(path))

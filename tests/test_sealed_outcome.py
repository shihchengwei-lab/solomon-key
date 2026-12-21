"""Judging accepts only verified sealed bytes, and every report field derives from one outcome."""
import json
from pathlib import Path
import shutil

import pytest

from goetia import contract, judge_cli, orobas, verification

ROOT = Path(__file__).resolve().parents[1]
OFFERING = ROOT / "examples" / "offering"
GOOD = (OFFERING / "scripted" / "attempt_5.py").read_text(encoding="utf-8")


def sealed_copy(tmp_path):
    for name in ("contract.py", "contract.seal.json"):
        shutil.copyfile(OFFERING / name, tmp_path / name)
    return tmp_path / "contract.py"


def test_a_sealed_contract_cannot_hold_bytes_that_miss_its_seal(tmp_path):
    path = sealed_copy(tmp_path)
    sealed = contract.open_sealed(path)
    with pytest.raises(contract.NotSealed) as edited:
        contract.Sealed(sealed.path, sealed.source + b"\n", sealed.seal)
    assert edited.value.changed
    path.with_suffix(".seal.json").unlink()
    with pytest.raises(contract.NotSealed) as missing:
        contract.open_sealed(path)
    assert not missing.value.changed


def test_the_judged_rules_are_the_sealed_bytes_not_a_later_edit(tmp_path):
    path = sealed_copy(tmp_path)
    sealed = contract.open_sealed(path)
    path.chmod(0o644)
    path.write_text('raise RuntimeError("edited after the seal was opened")\n', encoding="utf-8")
    assert sealed.module.NAME == "split_offering"
    assert Path(sealed.module.__file__) == sealed.path
    # The copy still passes its own rules, and the change on disk rejects the candidate.
    result = verification.evaluate(sealed, GOOD, 5)
    assert all(rule["ok"] for rule in result.trial["rules"])
    assert result.outcome.status == orobas.REJECTED
    assert "Contract changed after sealing" in result.verdict["reasons"][0]


def test_an_unsealed_contract_is_rejected_before_any_trial(tmp_path, monkeypatch):
    path = sealed_copy(tmp_path)
    path.with_suffix(".seal.json").unlink()
    (tmp_path / "candidate.py").write_text(GOOD, encoding="utf-8")
    monkeypatch.setattr(verification, "evaluate", lambda *args, **kwargs: pytest.fail("reached the evaluator"))
    for deep in (None, {"max_steps": 40, "extra_ops": 64}):
        report = judge_cli.judge_file(path, tmp_path / "candidate.py", 5, deep=deep)
        assert report == {"trial": None, "baseline_passed": False, "exit_code": 1, "verdict": {
            "passed": False, "reasons": ["Contract seal: Contract is not sealed. Review it, then run solomon seal <contract.py>."]}}


PASSING = {"loaded": True, "examples": [], "rules": [{"id": "R1", "text": "t", "ok": True}]}
FAILING = {"loaded": True, "examples": [], "rules": [{"id": "R1", "text": "t", "ok": False, "counterexample": {
    "input": {"x": 1}, "got": "2", "crash": None}}]}


@pytest.mark.parametrize("seal, scan, trial, deep_requested, status, baseline", [
    ([], [], PASSING, False, "passed", True),
    ([], [], {**PASSING, "deep": {"status": "passed"}}, True, "passed", True),
    (["broken seal"], [], None, False, "rejected", False),
    ([], ["import os"], None, True, "rejected", False),
    ([], [], FAILING, False, "rejected", False),
    ([], [], {**FAILING, "deep": {"status": "skipped-baseline"}}, True, "rejected", False),
    ([], [], {**FAILING, "deep": {"status": "failed"}}, True, "rejected", True),
    ([], [], PASSING, True, "inconclusive", True),
    ([], [], {**PASSING, "deep": {"status": "no-targets"}}, True, "inconclusive", True),
    ([], [], {**PASSING, "deep": {"status": "budget-exhausted"}}, True, "inconclusive", True),
    ([], [], {**PASSING, "deep": {"status": "invalid-model"}}, True, "inconclusive", True),
])
def test_one_status_decides_pass_exit_code_and_baseline(seal, scan, trial, deep_requested, status, baseline):
    outcome = orobas.outcome(seal, scan, trial, deep_requested)
    assert (outcome.status, outcome.baseline_passed) == (status, baseline)
    assert outcome.passed == (status == "passed")
    assert outcome.exit_code == {"passed": 0, "rejected": 1, "inconclusive": 2}[status]
    assert bool(outcome.reasons) == (status != "passed")
    assert json.loads(json.dumps(outcome.as_dict())) == {"passed": outcome.passed, "reasons": list(outcome.reasons)}

import json
from pathlib import Path

import pytest

from goetia import vassago
from goetia.vassago_runner import shrink_ops


def archive(path, *inputs):
    rules = [{"ok": False, "counterexample": {"input": x}} for x in inputs]
    return vassago.archive_counterexamples({"rules": rules}, path)


@pytest.mark.parametrize("entries", [["1", "Oops(", "2"], ["{'x': 1}", "Oops(", "{'x': 2}"]])
def test_replay_isolates_bad_entries(tmp_path, entries):
    contract = tmp_path / "contract.py"
    contract.write_text("""
from hypothesis import strategies as st
NAME = "echo"
EXAMPLES = []
INPUTS = {"x": st.just(0)}
def check(i, o):
    with open("seen", "a") as f:
        f.write(str(i["x"]))
    return i["x"] == o
RULES = [{"id": "R", "text": "echo", "check": check}]
""")
    candidate = tmp_path / "echo.py"
    candidate.write_text("def echo(x): return x")
    path = tmp_path / "saved.json"
    path.write_text(json.dumps({"inputs": entries}))
    result = vassago.trial(contract, candidate, 1, replay_file=path)
    assert result["replayed"] == 2
    assert (tmp_path / "seen").read_text().startswith("12")
    assert result["skipped"] == 1
    assert result["replay_errors"] == [{"index": 1, "error": "SyntaxError"}]
    assert archive(path, 2 if entries[0] == "1" else {"x": 2}) == 0
    path.write_text("{")
    result = vassago.trial(contract, candidate, 1, replay_file=path)
    assert result["replay_error"] == "JSONDecodeError"
    with pytest.warns(UserWarning):
        assert archive(path, {"x": 3}) == 0
    assert path.read_text() == "{"


def test_archive_identity_and_round_trip(tmp_path):
    path = tmp_path / "saved.json"
    assert archive(path, {"ops": [{"a": 1, "b": 2}, 3]}) == 1
    assert archive(path, {"ops": [{"b": 2, "a": 1}, 3]}) == 0
    assert archive(path, {"ops": [3, {"a": 1, "b": 2}]}) == 1
    assert archive(path, [1], (1,), {1: 2}, {"1": 2}) == 4
    before = path.read_bytes()
    with pytest.warns(UserWarning):
        assert archive(path, object(), float("nan")) == 0
    assert path.read_bytes() == before


@pytest.mark.parametrize("ops", [
    ["enable", 1, -1, "trigger"], [1, "enable", -1, "trigger"],
])
def test_cancelling_pair(ops):
    def call(i):
        seq = i["ops"]
        return ("enable" in seq and "trigger" in seq and sum(x for x in seq if isinstance(x, int)) == 0), None

    rule = {"check": lambda i, o: not o}
    inp, out, crash = shrink_ops(rule, call, {"init": {}, "ops": ops}, True, None)
    assert inp["ops"] == ["enable", "trigger"]
    assert out and crash is None


def test_shared_budget_and_failure_identity():
    calls = []

    def call(i):
        calls.append(len(i["ops"]))
        return None, "ValueError: unrelated"

    original = {"init": {}, "ops": list(range(100))}
    assert shrink_ops({"check": lambda i, o: False}, call, original, 1, None) == (original, 1, None)
    assert len(calls) == 200
    assert set(calls) == {98, 99}


def test_keep_last_confirmed_result_when_check_raises_or_budget_runs_out():
    def check(i, o):
        if o == 1:
            raise ValueError("missing setup")
        return False

    inp = {"init": {}, "ops": [1, 2, 3]}
    best = shrink_ops({"check": check}, lambda i: (len(i["ops"]), None), inp, 3, None, budget=3)
    assert best == ({"init": {}, "ops": [1, 2]}, 2, None)


def test_replay_reports_selected_trace(tmp_path):
    example = Path(__file__).resolve().parents[1] / "examples/incense_stage"
    path = tmp_path / "saved.json"
    archive(path, {"init": {"thresholds": [10, 30, 60, 100]},
                   "ops": [["offer", {"amount": x}] for x in [0, 10]]})
    result = vassago.trial(example / "contract.py", example / "scripted/attempt_1.py",
                           1, replay_file=path)
    failure = next(r for r in result["rules"] if r["id"] == "R4")
    assert failure["found_by"] == "replay"
    ce = failure["counterexample"]
    assert ce["input"]["ops"] == [["offer", {"amount": 10}]]
    assert "ValueError" not in ce["got"]
    assert "ValueError" not in str(ce["trace"])

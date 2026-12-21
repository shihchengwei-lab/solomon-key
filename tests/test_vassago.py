import json
from pathlib import Path

import pytest

from goetia import replay, vassago
from goetia.vassago_runner import shrink_ops


def archive(path, *inputs, unordered=False):
    rules = [{"ok": False, "counterexample": {"input": x}} for x in inputs]
    return vassago.archive_counterexamples({"rules": rules, "ignore_key_order": unordered}, path)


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
    with pytest.warns(UserWarning, match="saved input 1"):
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
    assert archive(path, {"ops": [{"b": 2, "a": 1}, 3]}, unordered=True) == 0
    assert archive(path, {"ops": [3, {"a": 1, "b": 2}]}) == 1
    assert archive(path, [1], (1,), {1: 2}, {"1": 2}) == 4
    before = path.read_bytes()
    class CustomList(list):
        pass

    with pytest.warns(UserWarning):
        assert archive(path, object(), float("nan"), {"nested": [CustomList()]}) == 0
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


@pytest.mark.parametrize("shrink", [False, True])
def test_replay_reports_selected_trace(tmp_path, shrink):
    example = Path(__file__).resolve().parents[1] / "examples/incense_stage"
    path = tmp_path / "saved.json"
    archive(path, {"init": {"thresholds": [10, 30, 60, 100]},
                   "ops": [["offer", {"amount": x}] for x in [0, 10]]})
    contract = tmp_path / "contract.py"
    contract.write_text((example / "contract.py").read_text(encoding="utf-8")
                        + f"\nSHRINK_REPLAY = {shrink}\n", encoding="utf-8")
    result = vassago.trial(contract, example / "scripted/attempt_1.py",
                           1, replay_file=path)
    failure = next(r for r in result["rules"] if r["id"] == "R4")
    assert failure["found_by"] == "replay"
    ce = failure["counterexample"]
    if not shrink:
        assert len(ce["input"]["ops"]) == 2
        return
    assert ce["input"]["ops"] == [["offer", {"amount": 10}]]
    assert "ValueError" not in ce["got"]
    assert "ValueError" not in str(ce["trace"])


def test_archive_keeps_unindexable_entry(tmp_path):
    path = tmp_path / "saved.json"
    huge = "0x" + "f" * 4000
    path.write_text(json.dumps({"inputs": [huge]}))
    with pytest.warns(UserWarning):
        assert archive(path, {"x": 2}) == 1
    assert json.loads(path.read_text())["inputs"] == [huge, "{'x': 2}"]


def test_wire_limit_is_local_to_one_input(tmp_path):
    rules = [{"ok": False, "counterexample": {"input": {"x": n}}} for n in (10**5000, 2)]
    result = json.loads(replay.report({"rules": rules}, machine=False))
    assert result["rules"][0]["counterexample"]["input_literal"] is None
    path = tmp_path / "saved.json"
    with pytest.warns(UserWarning, match="non-replayable"):
        assert vassago.archive_counterexamples(result, path) == 1
    assert json.loads(path.read_text())["inputs"] == ["{'x': 2}"]


def test_crash_shrinks_only_to_same_error():
    def call(i):
        ops = i["ops"]
        op = "fail" if "fail" in ops else "idle"
        return None, f"Broken: Step {len(ops)}: {op}() raised KeyError: missing"

    inp = {"init": {}, "ops": ["idle"] * 10 + ["fail"]}
    case, _, crash = shrink_ops({}, call, inp, *call(inp))
    assert case["ops"] == ["fail"] and crash == "Broken: Step 1: fail() raised KeyError: missing"


@pytest.mark.parametrize("unordered", [False, True])
def test_contract_controls_equivalence(tmp_path, unordered):
    contract, fn, path = (tmp_path / n for n in ("c.py", "f.py", "saved.json"))
    contract.write_text("""
from hypothesis import strategies as st
NAME = "f"
EXAMPLES = []
INPUTS = {"x": st.just({"b": 2, "a": 1})}
RULES = [{"id": "R", "text": "first", "check": lambda i, o: o == "a"}]
""" + ("REPLAY_IGNORE_KEY_ORDER = True\n" if unordered else ""))
    fn.write_text("def f(x): return next(iter(x))")
    archive(path, {"x": {"a": 1, "b": 2}})
    first = vassago.trial(contract, fn, 1, replay_file=path)
    assert vassago.archive_counterexamples(first, path) == int(not unordered)
    if not unordered:
        again = vassago.trial(contract, fn, 1, replay_file=path)
        assert again["rules"][0]["found_by"] == "replay"


def test_tuple_survives_trial_archive_replay(tmp_path):
    contract, fn, path = (tmp_path / n for n in ("c.py", "f.py", "saved.json"))
    contract.write_text("""
from hypothesis import strategies as st
NAME = "f"
EXAMPLES = []
INPUTS = {"x": st.just((1,))}
RULES = [{"id": "R", "text": "type", "check": lambda i, o: not o}]
""")
    fn.write_text("def f(x): return isinstance(x, tuple)")
    archive(path, {"x": [1]})
    first = vassago.trial(contract, fn, 1, replay_file=path)
    assert vassago.archive_counterexamples(first, path) == 1
    again = vassago.trial(contract, fn, 1, replay_file=path)
    assert again["rules"][0]["found_by"] == "replay"


@pytest.mark.parametrize("expression", ["frozenset({1})", "cycle"])
def test_nonliteral_cannot_be_archived_as_a_string(tmp_path, expression):
    contract, fn, path = (tmp_path / n for n in ("c.py", "f.py", "saved.json"))
    contract.write_text("""
from hypothesis import strategies as st
NAME = "f"
EXAMPLES = []
cycle = []
cycle.append(cycle)
INPUTS = {"x": st.just(VALUE)}
RULES = [{"id": "R", "text": "fail", "check": lambda i, o: False}]
""".replace("VALUE", expression))
    fn.write_text("def f(x): return 1")
    first = vassago.trial(contract, fn, 1)
    assert first["loaded"] and not first["rules"][0]["ok"]
    assert first["rules"][0]["counterexample"]["input_literal"] is None
    with pytest.warns(UserWarning, match="non-replayable"):
        assert vassago.archive_counterexamples(first, path) == 0
    assert not path.exists()


@pytest.mark.parametrize("slow", [False, True])
def test_machine_replay_keeps_evidence(tmp_path, slow):
    example = Path(__file__).resolve().parents[1] / "examples/incense_stage"
    contract, fn, path = (tmp_path / n for n in ("c.py", "f.py", "saved.json"))
    contract.write_text((example / "contract.py").read_text(encoding="utf-8")
                        + f"\nSHRINK_REPLAY = {slow}\n", encoding="utf-8")
    code = (example / "scripted/attempt_1.py").read_text(encoding="utf-8")
    fn.write_text(code + """
original = offer
def offer(state, amount):
    if amount == 7 and state["n"] == 0:
        import time
        time.sleep(10)
    return original(state, amount)
""", encoding="utf-8")
    case = {"init": {"thresholds": [10, 30, 60, 100]},
            "ops": [["offer", {"amount": x}] for x in [3, 7]]}
    entries = [] if slow else ["Oops(", "{}", repr({**case, "ops": [["offer", {}]]})]
    path.write_text(json.dumps({"inputs": entries + [repr(case)]}))
    result = vassago.trial(contract, fn, 1, timeout=4, use_v2=False, replay_file=path)
    assert result["loaded"], result
    failure = next(r for r in result["rules"] if r["id"] == "R4")
    assert failure["found_by"] == "replay"
    assert failure["counterexample"]["input"] == case
    if slow:
        assert result["shrink_error"] == "timeout"
    else:
        assert result["skipped"] == 3
        assert [e["index"] for e in result["replay_errors"]] == [0, 1, 2]

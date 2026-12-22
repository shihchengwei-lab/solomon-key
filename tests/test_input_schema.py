"""The function-input generator learns a contract's inputs from the contract alone."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from hypothesis import strategies as st

from goetia import contract, input_schema, vassago
from goetia.input_schema import NotDerivable, derive

ROOT = Path(__file__).resolve().parents[1]


def test_bounded_shapes_are_read_exactly():
    schema, valid = derive({
        "n": st.integers(min_value=-3, max_value=7),
        "pairs": st.lists(st.tuples(st.integers(0, 1), st.integers(2, 3)), min_size=1, max_size=4),
        "maybe": st.none() | st.integers(0, 9),
        "word": st.text(alphabet="ab。", min_size=1, max_size=5),
    })
    assert schema == {"fields": {
        "n": {"type": "int", "min": -3, "max": 7},
        "pairs": {"type": "list", "min_size": 1, "max_size": 4, "of": {"type": "tuple", "items": [
            {"type": "int", "min": 0, "max": 1}, {"type": "int", "min": 2, "max": 3}]}},
        "maybe": {"type": "optional", "of": {"type": "int", "min": 0, "max": 9}},
        "word": {"type": "str", "alphabet": "ab。", "min_size": 1, "max_size": 5},
    }}
    assert valid({"n": 0, "pairs": [(0, 2)], "maybe": None, "word": "a"})


def test_filters_at_every_depth_decide_which_records_are_used():
    _, valid = derive({
        "weights": st.lists(st.integers(0, 9).filter(lambda x: x != 5), min_size=1, max_size=3)
                     .filter(lambda ws: sum(ws) > 0),
        "slot": st.none() | st.tuples(st.integers(0, 9), st.integers(0, 9)).filter(lambda p: p[0] < p[1]),
    })
    assert valid({"weights": [0, 1], "slot": (1, 2)})
    assert valid({"weights": [1], "slot": None})
    assert not valid({"weights": [0, 0], "slot": None})
    assert not valid({"weights": [5, 1], "slot": None})
    assert not valid({"weights": [1], "slot": (2, 1)})


@pytest.mark.parametrize("field, strategy, reason", [
    ("n", st.integers(min_value=0), "min_value and max_value"),
    ("xs", st.lists(st.integers(0, 1)), "no max_size"),
    ("xs", st.lists(st.integers(0, 1), max_size=3, unique=True), "cannot read bounds"),
    ("s", st.text(max_size=3), "explicit alphabet"),
    ("s", st.text(alphabet="ab", max_size=3).map(str.upper), "cannot read bounds"),
    ("c", st.sampled_from([1, 2]), "cannot read bounds"),
    ("c", st.one_of(st.integers(0, 1), st.integers(5, 6)), "one_of"),
    ("b", st.builds(int), "cannot read bounds"),
    ("x", object(), "cannot read bounds"),
])
def test_anything_without_exact_bounds_is_refused_by_field(field, strategy, reason):
    with pytest.raises(NotDerivable) as refused:
        derive({"fine": st.integers(0, 1), field: strategy})
    assert str(refused.value).startswith(field) and reason in str(refused.value)


def test_a_declared_schema_wins_over_inputs():
    declared = {"fields": {"n": {"type": "int", "min": 0, "max": 1}}}
    odd = lambda record: record["n"] == 1
    mod = SimpleNamespace(INPUTS={"n": st.sampled_from([0, 1])}, INPUT_SCHEMA=declared, INPUT_VALID=odd)
    assert input_schema.for_contract(mod) == (declared, odd)


def test_the_onboarding_template_gets_the_generator():
    schema, _ = input_schema.for_contract(contract.load(ROOT / "goetia" / "templates" / "offering_contract.py"))
    assert schema == {"fields": {"total": {"type": "int", "min": 0, "max": 100_000},
                                 "temples": {"type": "int", "min": 1, "max": 60}}}


def _renamed_merit(tmp_path):
    """The merit example under a function name no table has ever heard of."""
    text = (ROOT / "examples" / "merit" / "contract.py").read_text(encoding="utf-8")
    wrong = (ROOT / "examples" / "vassago" / "bench" / "merit" / "wrong__float.py").read_text(encoding="utf-8")
    assert "allocate_by_merit" in text and "allocate_by_merit" in wrong
    (tmp_path / "contract.py").write_text(text.replace("allocate_by_merit", "share_out"), encoding="utf-8")
    (tmp_path / "cand.py").write_text(wrong.replace("allocate_by_merit", "share_out"), encoding="utf-8")
    return tmp_path / "contract.py", tmp_path / "cand.py"


def test_a_contract_nobody_registered_is_tested_with_generated_inputs(tmp_path):
    contract_path, candidate = _renamed_merit(tmp_path)
    result = vassago.trial(contract_path, candidate, trials=200)
    assert result["generator"]["inputs"] > 0
    assert [r["found_by"] for r in result["rules"] if not r["ok"]] == ["v2"]


def test_the_generator_needs_nothing_outside_the_package(tmp_path):
    """An installed copy has goetia/ and no examples/; the result must be the same there."""
    contract_path, candidate = _renamed_merit(tmp_path)
    home = tmp_path / "site-packages"
    shutil.copytree(ROOT / "goetia", home / "goetia", ignore=shutil.ignore_patterns("__pycache__", ".hypothesis"))
    script = ("import json, sys; from goetia import vassago; "
              "print(json.dumps(vassago.trial(sys.argv[1], sys.argv[2], trials=200)['generator']))")
    run = subprocess.run([sys.executable, "-c", script, str(contract_path), str(candidate)], cwd=tmp_path,
                         env={**os.environ, "PYTHONPATH": str(home)}, capture_output=True, text=True, check=True)
    assert json.loads(run.stdout) == vassago.trial(contract_path, candidate, trials=200)["generator"]
    assert json.loads(run.stdout)["inputs"] > 0


def test_an_unreadable_input_is_reported_not_silently_skipped(tmp_path):
    (tmp_path / "contract.py").write_text('''
from hypothesis import strategies as st
NAME = "pick"
EXAMPLES = []
INPUTS = {"x": st.sampled_from([1, 2])}
RULES = [{"id": "R", "text": "echo", "check": lambda i, o: o == i["x"]}]
''', encoding="utf-8")
    (tmp_path / "pick.py").write_text("def pick(x): return x", encoding="utf-8")
    result = vassago.trial(tmp_path / "contract.py", tmp_path / "pick.py", trials=20)
    assert result["generator"] == {"skipped": "x: cannot read bounds from SampledFromStrategy"}
    assert all(r["ok"] for r in result["rules"])


def test_stateful_contracts_do_not_use_the_function_generator():
    result = vassago.trial(ROOT / "examples" / "devotion" / "contract.py",
                           ROOT / "examples" / "devotion" / "bench" / "legit__good.py", trials=20)
    assert "generator" not in result and result["machine_plans"] > 0

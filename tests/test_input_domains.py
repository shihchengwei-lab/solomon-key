import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from hypothesis import strategies as st

from goetia import contract, machine

ROOT = Path(__file__).resolve().parents[1]
INCENSE = ROOT / "examples" / "incense_stage" / "contract.py"

CONTRACT = '''
KIND = "machine"
NAME = "bounded_offering"
DESCRIPTION = "Accept a positive offering while the total stays at most 24."
SIGNATURE = """
def start() -> int
def offer(state: int, amount: int) -> tuple[int, bool]
def total(state: int) -> int
"""
INIT = {}
COMMANDS = {"offer": {"amount": range(-5, 121)}}
QUERIES = ["total"]
MAX_STEPS = 12

def guards(state, action):
    amount = action[1]["amount"]
    return {"positive": amount > 0, "remaining_room": state + amount <= 24}

def transition(state, action):
    return state + action[1]["amount"] if all(guards(state, action).values()) else state

def trace_rule(init, start, steps):
    state = 0
    if start != {"total": state}:
        return False
    for step in steps:
        action = (step["op"], step["args"])
        admitted = all(guards(state, action).values())
        state = transition(state, action)
        if step["result"] is not admitted or step["after"] != {"total": state}:
            return False
    return True

RULES = [{"id": "R1", "scope": "trace", "text": "Only positive offerings within the cap are accepted.",
          "check": trace_rule}]
EXAMPLES = [{"init": {}, "start": {"total": 0}, "steps": [
    ("offer", {"amount": 12}, True, {"total": 12}),
    ("offer", {"amount": 0}, False, {"total": 12}),
]}]
DEEP_MODEL = {"version": 1, "start": 0, "init": {}, "guards": guards, "step": transition,
              "actions": [("offer", {"amount": 1})]}
'''
CANDIDATE = '''
def start():
    return 0

def offer(state, amount):
    if amount <= 0 or state + amount > 24:
        return state, False
    return state + amount, True

def total(state):
    return state
'''


class FiniteDomainTests(unittest.TestCase):
    def test_real_incense_accepts_legal_unsampled_one_even_before_no_sampling_needed(self):
        mod = contract.load(INCENSE)
        legacy_pool = machine.sample_pool(mod)
        self.assertNotIn({"amount": 1}, legacy_pool["commands"]["offer"])
        old = machine.deep_input_policy(mod)
        self.assertFalse(old("offer", {"amount": 1}))
        mod.COMMANDS["offer"]["amount"] = range(-5, 121)
        self.assertEqual(legacy_pool, machine.sample_pool(mod))
        with patch.object(machine, "sample_pool", side_effect=AssertionError("ordinary sample was consulted")):
            check = machine.deep_input_policy(mod)
            self.assertTrue(check("offer", {"amount": 1}))
            self.assertTrue(check("offer", {"amount": 0}))  # legal input, expected to be denied by the main rule
            self.assertFalse(check("offer", {"amount": 121}))
            self.assertFalse(check("offer", {"amount": True}))
            self.assertFalse(check("offer", {"amount": 1, "surplus": 0}))

    def test_only_legacy_fields_use_joint_sample_when_mixed(self):
        mod = SimpleNamespace(INIT={}, COMMANDS={
            "offer": {"amount": range(1, 8), "lot": st.text(), "year": st.integers()}}, EXAMPLES=[])
        with patch.object(machine, "sample_pool", return_value={"commands": {"offer": [
            {"amount": 7, "lot": "a", "year": 2026}, {"amount": 6, "lot": "b", "year": 2027},
        ]}}) as sample:
            check = machine.deep_input_policy(mod)
            self.assertTrue(check(None, {}))
            sample.assert_not_called()
            self.assertTrue(check("offer", {"amount": 1, "lot": "a", "year": 2026}))
            self.assertFalse(check("offer", {"amount": 1, "lot": "a", "year": 2027}))
            self.assertFalse(check("offer", {"amount": 0, "lot": "a", "year": 2026}))
            sample.assert_called_once()

    def test_tuple_and_stepped_range_preserve_type_and_step(self):
        mod = SimpleNamespace(INIT={"offset": range(-5, 6, 2)}, COMMANDS={
            "choose": {"value": ([1], False, "blank")}}, EXAMPLES=[], MAX_STEPS=12)
        check = machine.deep_input_policy(mod)
        self.assertTrue(check(None, {"offset": -3}))
        self.assertFalse(check(None, {"offset": 0}))
        self.assertTrue(check("choose", {"value": [1]}))
        self.assertFalse(check("choose", {"value": [True]}))
        self.assertFalse(check("choose", {"value": 0}))
        for example in machine.sample_pool(mod)["commands"]["choose"]:
            self.assertTrue(check("choose", example))

    def test_explicit_example_conflicts_are_not_silently_added_to_pool(self):
        mod = SimpleNamespace(INIT={}, COMMANDS={"offer": {"amount": (0, 1)}},
                              EXAMPLES=[{"init": {}, "steps": [("offer", {"amount": 2}, None, {})]}])
        with self.assertRaisesRegex(ValueError, "example 1"):
            machine.sample_pool(mod)

    def test_stale_replay_is_filtered_only_for_opted_in_domains(self):
        mod = SimpleNamespace(INIT={}, COMMANDS={"offer": {"amount": range(-5, 121)}})
        valid = {"init": {}, "ops": [("offer", {"amount": 0})]}
        stale = {"init": {}, "ops": [("offer", {"amount": 121})]}
        self.assertEqual(machine.filter_finite_inputs(mod, [valid, stale]), [valid])
        mod.COMMANDS["offer"]["amount"] = st.integers(-5, 120)
        self.assertEqual(machine.filter_finite_inputs(mod, [valid, stale]), [valid, stale])

    def test_empty_finite_domain_is_not_a_deep_configuration(self):
        mod = SimpleNamespace(INIT={}, COMMANDS={"offer": {"amount": ()}}, EXAMPLES=[])
        with self.assertRaisesRegex(ValueError, "cannot be empty"):
            machine.deep_input_policy(mod)


class FiniteDomainCliTests(unittest.TestCase):
    def command(self, home, *args):
        return subprocess.run([sys.executable, str(ROOT / "solomon.py"), *args], cwd=home,
                              capture_output=True, encoding="utf-8", timeout=45)

    def test_sealed_cli_runs_late_route_with_amount_missing_from_normal_pool(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            c = d / "contract.py"
            c.write_text(CONTRACT, encoding="utf-8")
            (d / "candidate.py").write_text(CANDIDATE, encoding="utf-8")
            pool = machine.sample_pool(contract.load(c))
            self.assertNotIn({"amount": 1}, pool["commands"]["offer"])
            seal = self.command(d, "seal", "contract.py", "--yes")
            self.assertEqual(seal.returncode, 0, seal.stderr)
            r = self.command(d, "judge", "--deep", "contract.py", "candidate.py", "--trials", "12", "--json")
            self.assertEqual(r.returncode, 0, (r.stderr, r.stdout))
            report = json.loads(r.stdout)["trial"]["deep"]
            self.assertEqual(report["extra_ops"], 25)
            self.assertEqual(report["plans"][0]["input"]["ops"], [["offer", {"amount": 1}]] * 25)

    def test_outside_domain_reports_configuration_not_candidate_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "contract.py").write_text(CONTRACT.replace('"actions": [("offer", {"amount": 1})]',
                                                           '"actions": [("offer", {"amount": 121})]'), encoding="utf-8")
            (d / "candidate.py").write_text(CANDIDATE, encoding="utf-8")
            seal = self.command(d, "seal", "contract.py", "--yes")
            self.assertEqual(seal.returncode, 0, seal.stderr)
            r = self.command(d, "judge", "--deep", "contract.py", "candidate.py", "--trials", "12", "--json")
            self.assertEqual(r.returncode, 2, (r.stderr, r.stdout))
            info = json.loads(r.stdout)
            self.assertTrue(info["baseline_passed"])
            self.assertEqual(info["trial"]["deep"]["status"], "invalid-model")


if __name__ == "__main__":
    unittest.main()

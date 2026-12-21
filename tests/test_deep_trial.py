import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from goetia import deep_trial, vassago

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "deep_trial"


def example_plan():
    from goetia import contract, machine
    mod = contract.load(EXAMPLE / "contract.py")
    return mod.DEEP_MODEL, {"normal_steps": machine.max_steps(mod), "accepts": machine.deep_input_policy(mod)}


class DeepPlannerTests(unittest.TestCase):
    def test_route_is_shortest_and_above_normal_horizon(self):
        model, policy = example_plan()
        found = deep_trial.plan(model, **policy, max_steps=40, extra_ops=64)
        self.assertEqual(found["status"], "planned")
        self.assertEqual(found["extra_ops"], 25)
        self.assertEqual(found["plans"][0]["target"]["guard"], "donation_room")
        self.assertEqual(found["plans"][0]["target"]["minimum_steps"], 25)
        self.assertEqual(found, deep_trial.plan(model, **policy, max_steps=40, extra_ops=64))

    def test_reports_budget_horizon_and_invalid_input(self):
        model, policy = example_plan()
        limited = deep_trial.plan(model, **policy, max_steps=40, extra_ops=24)
        self.assertEqual((limited["status"], limited["minimum_selected_ops"], limited["plans"]),
                         ("budget-exhausted", 25, []))
        short = deep_trial.plan(model, **policy, max_steps=24, extra_ops=64)
        self.assertEqual(short["status"], "no-targets")
        with self.assertRaisesRegex(ValueError, "machine input policy"):
            deep_trial.plan(model | {"actions": [("unknown", {})]}, **policy, max_steps=40, extra_ops=64)
        with self.assertRaisesRegex(ValueError, "reachable states"):
            with patch.object(deep_trial, "MAX_STATES", 2):
                deep_trial.plan(model, **policy, max_steps=40, extra_ops=64)

    def test_failures_cannot_claim_model_state_change_on_denial(self):
        model, policy = example_plan()
        model = model | {"step": lambda state, action: (1, 0, 0, 0, 0)}
        with self.assertRaisesRegex(ValueError, "denied action"):
            deep_trial.plan(model, **policy, max_steps=40, extra_ops=64)

    def test_allow_and_deny_frontiers_use_optional_lifecycle_tail(self):
        def guards(s, act):
            if act[0] == "advance":
                return {}
            if act[0] == "launch":
                return {"primed": s >= 3}
            return {"open": s >= 4}

        def step(s, act):
            if not all(guards(s, act).values()):
                return s
            return min(6, s + 1)

        m = {"version": 1, "init": {}, "start": 0, "actions": [(k, {}) for k in ("advance", "launch", "finish")],
             "guards": guards, "step": step}
        accepts = lambda name, args: name in (None, "advance", "launch", "finish") and args == {}
        found = deep_trial.plan(m, normal_steps=2, accepts=accepts, max_steps=12, extra_ops=6)
        self.assertEqual(found["plans"][0]["target"]["minimum_steps"], 4)
        self.assertEqual(len(found["plans"][0]["input"]["ops"]), 6)
        self.assertEqual(found["extra_ops"], 6)
        snug = deep_trial.plan(m, normal_steps=2, accepts=accepts, max_steps=12, extra_ops=4)
        self.assertEqual(snug["extra_ops"], 4)


class DeepCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        cls.path = Path(cls.scratch.name)
        cls.contract = cls.path / "contract.py"
        cls.good = cls.path / "good.py"
        cls.bad = cls.path / "bad.py"
        cls.early = cls.path / "early.py"
        cls.contract.write_bytes((EXAMPLE / "contract.py").read_bytes())
        cls.good.write_bytes((EXAMPLE / "answer_1.py").read_bytes())
        text = cls.good.read_text(encoding="utf-8")
        cls.bad.write_text(text.replace('state["donated"] >= 4', 'state["donated"] >= 5'), encoding="utf-8")
        cls.early.write_text(text.replace('state["donated"] >= 4', 'state["donated"] >= 0'), encoding="utf-8")
        sealed = cls.run_cli("seal", str(cls.contract), "--yes")
        assert sealed.returncode == 0, (sealed.stdout, sealed.stderr)

    @staticmethod
    def run_cli(*args):
        return subprocess.run([sys.executable, str(ROOT / "solomon.py"), *args],
                              capture_output=True, text=True, encoding="utf-8", timeout=45)

    def deep_cli(self, candidate, *args):
        res = self.run_cli("deep-trial", str(self.contract), str(candidate), "--trials", "12", "--json", *args)
        return res.returncode, json.loads(res.stdout)

    def test_only_opt_in_catches_fifth_donation_and_does_not_pollute_default(self):
        baseline = vassago.trial(self.contract, self.bad, 12)
        self.assertTrue(all(r["ok"] for r in baseline["rules"]))
        code, report = self.deep_cli(self.bad)
        self.assertEqual(code, 1)
        self.assertTrue(report["baseline_passed"])
        trial = report["trial"]
        self.assertEqual(trial["deep"]["status"], "failed")
        hit = next(r for r in trial["rules"] if not r["ok"])
        self.assertEqual(hit["found_by"], "deep")
        self.assertEqual(len(hit["counterexample"]["input"]["ops"]), 25)
        self.assertFalse(self.contract.with_name("counterexamples.json").exists())
        self.assertEqual(vassago.trial(self.contract, self.bad, 12), baseline)

    def test_good_candidate_matches_ordinary_pipeline(self):
        code, result = self.deep_cli(self.good)
        self.assertEqual(code, 0)
        trial = result["trial"]
        self.assertEqual(trial.pop("deep")["status"], "passed")
        self.assertEqual(trial, vassago.trial(self.contract, self.good, 12))

    def test_baseline_failure_is_not_replaced_by_deep(self):
        code, result = self.deep_cli(self.early)
        self.assertEqual(code, 1)
        self.assertEqual(result["trial"]["deep"]["status"], "skipped-baseline")
        self.assertFalse(result["baseline_passed"])

    def test_budget_and_no_target_are_not_success(self):
        code, result = self.deep_cli(self.good, "--extra-ops", "24")
        self.assertEqual(code, 2)
        self.assertFalse(result["verdict"]["passed"])
        self.assertEqual(result["trial"]["deep"]["minimum_selected_ops"], 25)
        code, result = self.deep_cli(self.good, "--max-steps", "24")
        self.assertEqual(code, 2)
        self.assertEqual(result["trial"]["deep"]["status"], "no-targets")

    def test_environment_cannot_implicitly_enable_opt_in(self):
        with patch.dict(os.environ, {"SOLOMON_DEEP_TRIAL": '{"max_steps":40,"extra_ops":64}'}):
            trial = vassago.trial(self.contract, self.bad, 12)
        self.assertNotIn("deep", trial)
        self.assertTrue(all(r["ok"] for r in trial["rules"]))

    def test_bad_budget_is_an_actionable_configuration_error(self):
        code, result = self.deep_cli(self.good, "--extra-ops", "0")
        self.assertEqual(code, 2)
        self.assertIn("--extra-ops", result["error"])

    def test_canonical_judge_keeps_deep_profile_and_compatibility_alias_equivalent(self):
        for candidate, extra, expected in ((self.good, "64", 0), (self.bad, "64", 1), (self.good, "24", 2)):
            with self.subTest(candidate=candidate.name, extra=extra):
                common = [str(self.contract), str(candidate), "--trials", "12",
                          "--extra-ops", extra, "--json"]
                canonical = self.run_cli("judge", "--deep", *common)
                alias = self.run_cli("deep-trial", *common)
                self.assertEqual((canonical.returncode, alias.returncode), (expected, expected))
                self.assertEqual(json.loads(canonical.stdout), json.loads(alias.stdout))

    def test_ordinary_judge_does_not_turn_on_deep_implicitly(self):
        args = ("judge", str(self.contract), str(self.bad), "--trials", "12", "--json")
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("deep", json.loads(result.stdout)["trial"])
        error = self.run_cli(*args, "--extra-ops", "64")
        self.assertEqual(error.returncode, 2)
        self.assertIn("require --deep", json.loads(error.stdout)["error"])

    def test_canonical_judge_accepts_existing_function_contract_without_a_deep_model(self):
        offering = ROOT / "examples" / "offering"
        c = self.path / "offering.py"
        c.write_bytes((offering / "contract.py").read_bytes())
        c.with_suffix(".seal.json").write_bytes((offering / "contract.seal.json").read_bytes())
        p = offering / "scripted" / "attempt_5.py"
        result = self.run_cli("judge", str(c), str(p), "--trials", "12", "--json")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("deep", json.loads(result.stdout)["trial"])

    def test_unsealed_contract_does_not_run(self):
        path = self.path / "unsealed.py"
        path.write_bytes(self.contract.read_bytes())
        res = self.run_cli("deep-trial", str(path), str(self.good), "--trials", "12", "--json")
        self.assertEqual(res.returncode, 1)
        result = json.loads(res.stdout)
        self.assertIsNone(result["trial"])


if __name__ == "__main__":
    unittest.main()

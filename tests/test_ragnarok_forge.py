import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from experiments import forge_final
import ragnarok_forge as forge

ROOT = Path(__file__).resolve().parent.parent


class ForgeTests(unittest.TestCase):
    def test_win_requires_a_new_mechanism_and_no_lost_cases(self):
        self.assertEqual(forge.decision({"a": [], "b": []}, {"repeat"}, {"repeat"}), (False, []))
        self.assertEqual(forge.decision({"a": [], "b": ["lost"]}, {"repeat"}, {"repeat", "lifecycle"}),
                         (False, ["lifecycle"]))
        self.assertEqual(forge.decision({"a": [], "b": []}, {"repeat"}, {"repeat", "lifecycle"}),
                         (True, ["lifecycle"]))

    def test_every_arm_freezes_before_the_first_holdout_load(self):
        calls = []
        actual = forge.evolve

        def record(task, deck, protected, faults, witnesses):
            calls.append(("evolve", task.name, protected))
            return actual(task, deck, protected, faults, witnesses)

        def holdout(task):
            calls.append(("holdout", task.name))
            return tuple(forge_final.holdout(task))

        with patch.object(forge, "evolve", record):
            forge.comparison(load_holdout=holdout)
        self.assertEqual([row[0] for row in calls], ["evolve"] * 4 + ["holdout"] * 2)

    def test_budget_even_when_challenger_stalls(self):
        report = forge.comparison()
        for value in report["tasks"].values():
            inc, ch = (value["arms"][k] for k in ("incumbent", "challenger"))
            for arm in (inc, ch):
                self.assertEqual(len(arm["rounds"]), 3)
                self.assertEqual(arm["deck_evaluations"], 1 + 3 * 24)
                self.assertEqual(arm["event_pairs_checked"], 73 * arm["training_faults"] * 8 * 8)
            self.assertEqual(inc["event_pairs_checked"], ch["event_pairs_checked"])

    def test_phases_are_separate_and_report_is_reproducible(self):
        for task in forge.TASKS:
            train = {v.key for v in forge.training(task)}
            final = {v.key for v in forge_final.holdout(task)}
            self.assertFalse(train & final)
        raw = subprocess.check_output([sys.executable, "ragnarok_forge.py"], cwd=ROOT, text=True)
        result = json.loads(raw)
        saved = json.loads((ROOT / "docs/ragnarok-forge-report.json").read_text(encoding="utf-8"))
        self.assertEqual(result, saved)
        self.assertEqual(result["selected"], "incumbent")
        self.assertEqual(result["new_fault_mechanisms"], [])
        self.assertEqual([len(t["lost"]) for t in result["tasks"].values()], [6, 9])


if __name__ == "__main__":
    unittest.main()

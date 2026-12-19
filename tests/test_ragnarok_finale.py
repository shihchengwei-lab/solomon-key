import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import ragnarok_finale as finale

ROOT = Path(__file__).resolve().parent.parent


class FinaleTests(unittest.TestCase):
    def test_gate_distinguishes_entry_contract_and_adoption(self):
        report = finale.verdict_round()
        rows = {row["case"]: row for row in report["cases"]}
        self.assertEqual(report["matched"], 7)
        self.assertTrue(rows["passed-but-lost-observation"]["contract_passed"])
        self.assertEqual(rows["passed-but-lost-observation"]["adoption"], "keep_incumbent")
        self.assertEqual(rows["missing-trial"]["adoption"], "insufficient_evidence")

    def test_static_fixtures_do_not_execute_or_enter_the_forge(self):
        with patch.object(finale.vassago, "trial", side_effect=AssertionError("unexpected execution")):
            report = finale.admission_round()
        self.assertEqual(report["matched"], 8)
        self.assertEqual(sum(row["admitted"] for row in report["cases"]), 4)
        self.assertTrue(all(row["adoption"] == "decline_entry" for row in report["cases"] if not row["admitted"]))

    def test_all_three_lanes_from_the_cli(self):
        report = json.loads(subprocess.check_output(
            [sys.executable, "ragnarok_finale.py", "--json"], cwd=ROOT, text=True))
        committed = json.loads((ROOT / "docs/ragnarok-finale-report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["series"], committed["series"])
        self.assertEqual(report["forge"]["matched"], 3)
        self.assertEqual(sum(row["heldout"] for row in report["forge"]["per_contract"].values()), 205)
        self.assertEqual(report["verdict"]["matched"], 7)
        self.assertEqual(report["admission"]["matched"], 8)


if __name__ == "__main__":
    unittest.main()

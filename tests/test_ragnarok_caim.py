import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from experiments.caim_cases import Case, training
import ragnarok_caim as duel

ROOT = Path(__file__).resolve().parent.parent


class CaimDuelTests(unittest.TestCase):
    def test_replaces_budgeted_proposals_without_promoting_ties(self):
        value = (39, 65)
        baseline = duel.proposals(value)
        self.assertNotIn((52, 78), baseline)
        new = duel.proposals(value, (("shift", 13),))
        self.assertIn((52, 78), new)
        self.assertLessEqual(len(new), duel.BUDGET)
        self.assertEqual(new, duel.proposals(value, (("shift", 13),)))
        a = duel.judge(training(), ())
        self.assertFalse(duel.improves(a, a))

    def test_none_is_a_valid_counterexample_value(self):
        case = Case("nullable", 1, (
            ("type", lambda x: x is None or x == 1),
            ("required", lambda x: x == 1),
        ), "required", None)
        hits, wrong = duel.judge((case,), ())
        self.assertEqual(hits["nullable"], (None,))
        self.assertEqual(wrong["nullable"], ())

    def test_false_alarm_or_lost_detection_prevents_promotion(self):
        baseline = ({"a": (3,), "b": (), "c": ()}, {"a": (), "b": (), "c": ()})
        replaces_old = ({"a": (), "b": (4,), "c": (5,)}, baseline[1])
        false_alarm = ({"a": (3,), "b": (4,), "c": ()}, {**baseline[1], "b": (None,)})
        self.assertFalse(duel.improves(baseline, replaces_old))
        self.assertFalse(duel.improves(baseline, false_alarm))

    def test_opens_final_after_strategy_is_selected_once(self):
        events = []

        def train(*_):
            events.append("train")
            return (), {}

        def final():
            events.append("final")
            return training()

        with patch.object(duel, "evolve", train):
            self.assertFalse(duel.campaign(load_final=final)["promoted"])
        self.assertEqual(events, ["train", "final"])

    def test_cli_keeps_old_hits_and_matches_written_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            report = json.loads(subprocess.check_output(
                [sys.executable, "ragnarok_caim.py", "--out", str(path), "--json"], cwd=ROOT, text=True))
            self.assertEqual(report, json.loads(path.read_text(encoding="utf-8")))
        self.assertEqual(report["final"]["total_omissions"], 6)
        self.assertEqual(report["final"]["caim"], 3)
        self.assertEqual(report["final"]["einherjar"], 5)
        self.assertEqual(report["final"]["einherjar_false_alarms"], [])
        self.assertEqual(report["final"]["lost"], [])
        self.assertEqual(len(report["evolution"]["old_before"]), 25)
        self.assertEqual(report["evolution"]["old_before"], report["evolution"]["old_after"])
        self.assertTrue(report["promoted"])


if __name__ == "__main__":
    unittest.main()

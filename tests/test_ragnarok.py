import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import ragnarok
import valhalla_learn as learn

ROOT = Path(__file__).resolve().parent.parent


class RagnarokTests(unittest.TestCase):
    def test_one_slot_one_probe_and_same_budget(self):
        schema = learn.schema_for(learn.training_cases()[1])
        baseline = ragnarok.forge(())(schema, 32, 3)
        challenger = ragnarok.forge((((1, 7), 15),))
        rows = challenger(schema, 32, 3)
        self.assertEqual(rows, challenger(schema, 32, 3))
        self.assertEqual([i for i, (a, b) in enumerate(zip(baseline, rows)) if a != b], [15])
        self.assertEqual(rows[15]["today"], rows[15]["expires"] + 7)
        self.assertEqual(len(rows), 32)

    def test_preservation_is_casewise_not_total(self):
        a = {"one": (False, 3), "two": (False, None), "three": (True, None)}
        b = {"one": (False, None), "two": (False, 5), "three": (True, 8)}
        self.assertEqual(ragnarok.lost_hits(a, b), ["one", "three"])

    def test_final_suite_loaded_once_after_entrant_frozen(self):
        events = []
        plan = (((1, 7), 15),)

        def train(*_):
            events.append("train")
            return plan, {}

        def gate(submitted):
            events.append("gate")
            self.assertEqual(submitted, plan)
            return {"passed": False}

        def final():
            events.append("final")
            return learn.training_cases()

        with patch.object(ragnarok, "training", train):
            result = ragnarok.campaign(final_loader=final, full_gate=gate)
        self.assertEqual(events, ["train", "gate", "final"])
        self.assertEqual(result["entrant"], ())
        self.assertEqual(result["selected_plan"], ())
        self.assertFalse(result["promoted"])

    def test_cli_campaign(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            ritual = subprocess.check_output(
                [sys.executable, "ragnarok.py", "--out", str(path)], cwd=ROOT, text=True)
            report = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(report["budget"], 32)
        self.assertLessEqual(len(report["evolution"]["rounds"]), ragnarok.MAX_ROUNDS)
        self.assertIn("Ragnarok", ritual)
        for seat in ("Lamport", "Dijkstra", "Thompson", "Hughes", "Liskov", "Beck", "女武神"):
            self.assertIn(seat, ritual)
        self.assertEqual({v["total"] for v in report["ragnarok"]["scores"].values()}, {24})
        self.assertTrue(report["full_guard"]["passed"])


if __name__ == "__main__":
    unittest.main()

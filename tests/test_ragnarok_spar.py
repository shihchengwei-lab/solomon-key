import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import ragnarok_spar as spar
from experiments.lending_rules import Variant, training_mutants

ROOT = Path(__file__).resolve().parent.parent


class SparringTests(unittest.TestCase):
    def test_shortest_witness_is_real(self):
        v = Variant("cancel changes completed loan", (("loaned", "C", "free"),))
        self.assertEqual(spar.shortest(v), "HPC")
        self.assertIsNone(spar.failure("HP", v))
        self.assertEqual(spar.failure("HPC", v)["expected"], "loaned")

    def test_each_response_preserves_earned_training_hits_and_budget(self):
        base, _ = spar.start_decks()
        pool = tuple(training_mutants())
        old = spar.hits(base, pool)
        target = next(v for v in pool if v.name not in old)
        final, checked = spar.improve(base, pool, spar.shortest(target))
        self.assertGreater(checked, 0)
        self.assertTrue(old <= spar.hits(final, pool))
        self.assertEqual(len(final), spar.SLOTS)
        self.assertTrue(all(len(t) == spar.WIDTH for t in final))

    def test_final_is_loaded_after_both_turns(self):
        events = []

        def turn(*_):
            events.append("turn")
            return None

        def finish():
            events.append("final")
            return (Variant("fresh", (("retired", "H", "free"),)),)

        with patch.object(spar, "turn", turn):
            spar.campaign(final_loader=finish)
        self.assertEqual(events, ["turn", "turn", "final"])

    def test_disallows_training_edges_in_final(self):
        with self.assertRaisesRegex(ValueError, "訓練"):
            spar.campaign(limit=1, final_loader=lambda: (next(training_mutants()),))

    def test_cli_replays_published_report_and_rejects_regression(self):
        result = json.loads(subprocess.check_output([sys.executable, "ragnarok_spar.py"], cwd=ROOT, text=True))
        expected = json.loads((ROOT / "docs/ragnarok-spar-report.json").read_text(encoding="utf-8"))
        self.assertEqual(result, expected)
        self.assertEqual(result["verdict"], "goetia")
        self.assertEqual(result["scores"]["goetia"]["after"], 8)
        self.assertEqual(result["scores"]["einherjar"]["after"], 4)
        self.assertTrue(all(not s["promoted"] for s in result["scores"].values()))


if __name__ == "__main__":
    unittest.main()

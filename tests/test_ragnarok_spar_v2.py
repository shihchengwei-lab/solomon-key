import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from experiments.lending_history_final import HistoryFault, final_faults
from experiments.lending_rules import ORACLE
import ragnarok_spar as arena
import ragnarok_spar_v2 as guard

ROOT = Path(__file__).resolve().parent.parent


class CoverageGuardTests(unittest.TestCase):
    def test_adjacent_context_requires_more_than_the_same_edge(self):
        edge = ("free", "R")
        fault = HistoryFault(edge, edge, "held")
        self.assertFalse(fault.detects_on("RNNNNNNN"))
        self.assertFalse(fault.detects_on("RNRNNNNN"))
        self.assertTrue(fault.detects_on("RRNNNNNN"))
        self.assertEqual(arena.covered_edges(("RNNNNNNN",)), arena.covered_edges(("RRNNNNNN",)))
        self.assertTrue(all(ORACLE.step(*f.next_edge) != f.target for f in final_faults()))

    def test_evaluation_opens_after_both_training_runs(self):
        events = []
        before = arena.start_decks()

        def record(*, limit, starts, protect_edges):
            events.append(("prepare", protect_edges))
            self.assertEqual(starts, before)
            return starts, starts, (), [], "test"

        def fresh():
            events.append("fresh")
            return tuple(final_faults())

        def prior():
            events.append("prior")
            return ()

        with patch.object(arena, "prepare", record):
            guard.compare(fresh_loader=fresh, previous_loader=prior)
        self.assertEqual(events, [("prepare", False), ("prepare", True), "prior", "fresh"])

    def test_protects_coverage_and_preserves_budget(self):
        before, after, _, _, _ = arena.prepare(protect_edges=True)
        for base, candidate in zip(before, after, strict=True):
            self.assertTrue(arena.covered_edges(base) <= arena.covered_edges(candidate))
            self.assertEqual(len(candidate), arena.SLOTS)
            self.assertTrue(all(len(trace) == arena.WIDTH for trace in candidate))

    def test_cli_matches_report_and_declines_context_regression(self):
        raw = subprocess.check_output([sys.executable, "ragnarok_spar_v2.py"], cwd=ROOT, text=True)
        result = json.loads(raw)
        expected = json.loads((ROOT / "docs/ragnarok-spar-guard-report.json").read_text(encoding="utf-8"))
        self.assertEqual(result, expected)
        guarded = result["runs"]["guarded"]["teams"]
        self.assertEqual(guarded["goetia"]["old_regression"]["lost"], [])
        self.assertEqual(guarded["einherjar"]["old_regression"]["lost"], [])
        self.assertEqual(len(guarded["goetia"]["fresh_history"]["lost"]), 1)
        self.assertFalse(guarded["goetia"]["promoted"])
        self.assertTrue(guarded["einherjar"]["promoted"])


if __name__ == "__main__":
    unittest.main()

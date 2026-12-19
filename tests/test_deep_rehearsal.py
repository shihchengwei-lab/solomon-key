import json
from pathlib import Path
import subprocess
import sys
import unittest

from einherjar.deep_rehearsal import catalog, new_policy
from einherjar.deep_reserved import CONTRACTS, reserved
from einherjar.transfer import WIDTH, generic, judge, trace_features


class DeepRehearsalTests(unittest.TestCase):
    def test_graph_catalog_respects_trace_width(self):
        def step(n, e):
            return n + (e == "A")
        routes, graph = catalog(0, "AB", step)
        self.assertEqual(max(map(len, routes.values())), WIDTH)
        self.assertNotIn(WIDTH, graph)

    def test_replacement_preserves_all_incumbent_edges(self):
        for name, start, alphabet, step in CONTRACTS:
            original = generic(alphabet, 211)
            proposal, rounds = new_policy(start, alphabet, step, original, 0, True)
            def edges(deck):
                return set().union(*(trace_features(start, step, lambda x: x, r)[0] for r in deck))
            with self.subTest(task=name):
                self.assertLessEqual(edges(original), edges(proposal))
                self.assertEqual(len(original), len(proposal))
                self.assertTrue(all(len(r) == WIDTH for r in proposal))

    def test_practice_variants_are_reachable_within_budget(self):
        for name, start, alphabet, step in CONTRACTS:
            routes, graph = catalog(start, alphabet.replace(".", ""), step)
            traces = [routes[s] + e for s, row in graph.items() for e in row]
            for family, fn in reserved()[name].items():
                with self.subTest(task=name, fault=family):
                    self.assertTrue(judge(start, step, fn, traces))

    def test_entrypoint_reproduces_frozen_report(self):
        root = Path(__file__).resolve().parents[1]
        run = subprocess.check_output([sys.executable, "valhalla.py", "deep-trial"], cwd=root)
        report = json.loads(run)
        expected = json.loads((root / "experiments/einherjar/deep-report.json").read_text())
        self.assertEqual(report, expected)
        self.assertEqual(report["status"], "keep-profile-one")
        self.assertTrue(all(not r["lost"] for r in report["transfer"]))

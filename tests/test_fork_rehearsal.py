import json
from pathlib import Path
import unittest

from einherjar.deep_rehearsal import catalog
from einherjar.fork_confirmation import CONTRACTS, variants
from einherjar.fork_packer import pack_deck
from einherjar.fork_rehearsal import fork_deck
from einherjar.transfer import WIDTH, SLOTS, generic, judge, trace_features


class ForkRehearsalTests(unittest.TestCase):
    def test_each_public_rehearsal_fault_can_be_observed_within_budget(self):
        panel = variants()
        for name, start, alphabet, step in CONTRACTS:
            routes, graph = catalog(start, alphabet.replace(".", ""), step)
            traces = [routes[s] + e for s, row in graph.items() for e in row]
            for label, variant in panel[name].items():
                with self.subTest(name=name, label=label):
                    self.assertTrue(judge(start, step, variant, traces))

    def test_packer_emits_actual_pairs_with_shared_prefix(self):
        _, start, alphabet, step = CONTRACTS[0]
        traces, rows = pack_deck(start, alphabet, step, generic(alphabet, 307), 4, 3, 1)
        self.assertEqual(len(traces), SLOTS)
        self.assertTrue(all(len(t) == WIDTH and set(t) <= set(alphabet) for t in traces))
        self.assertTrue(rows)
        for r in rows:
            a, b = r["paired"]
            self.assertIn(a, traces)
            self.assertIn(b, traces)
            n = len(r["prefix"])
            self.assertEqual(a[:n], r["prefix"])
            self.assertEqual(b[:n], r["prefix"])
            self.assertNotEqual(a[n], b[n])

    def test_patcher_retains_observed_edges(self):
        for name, start, alphabet, step in CONTRACTS:
            incumbent = generic(alphabet, 313)
            patched, _ = fork_deck(start, alphabet, step, incumbent, 2, 1)
            def edges(deck):
                return set().union(*(trace_features(start, step, lambda s: s, trace)[0] for trace in deck))
            with self.subTest(name=name):
                self.assertEqual(len(patched), SLOTS)
                self.assertTrue(edges(incumbent) <= edges(patched))

    def test_report_gate(self):
        report = json.loads((Path(__file__).parents[1] / "experiments/einherjar/fork-report.json").read_text())
        self.assertEqual(report["budget"], [SLOTS, WIDTH])
        if report["status"] == "qualified":
            self.assertTrue(report["reserved"])
            self.assertTrue(all(not row["lost"] for row in report["reserved"]))
            for name, *_ in CONTRACTS:
                rows = [row for row in report["reserved"] if row["task"] == name]
                self.assertGreaterEqual(len({f for r in rows for f in r["gained"]}), 2)
                self.assertGreaterEqual(sum(bool(r["gained"]) for r in rows), 2)

import json
from pathlib import Path
import subprocess
import sys
import unittest

from einherjar.forge import atlas, coverage_added, prepare
from einherjar.transfer import generic, trace_features, WIDTH, SLOTS
from einherjar.transfer_fixtures import CONTRACTS
from einherjar.transfer_final import calibration

ROOT = Path(__file__).resolve().parents[1]


class ForgeTests(unittest.TestCase):
    def test_calibration_requires_two_samples_and_caps_saved(self):
        s = ("off", 0, 1)
        for event in "WMS":
            s = calibration(s, event)
        self.assertEqual(s, ("warm", 1, 1))
        s = calibration(calibration(s, "M"), "S")
        self.assertEqual(s, ("off", 0, 2))
        for event in "WMMS":
            s = calibration(s, event)
        self.assertEqual(s, ("off", 0, 2))

    def test_atlas_does_not_discard_reference_edges(self):
        for name, start, step, _, before, after, _ in prepare(CONTRACTS, (7,), atlas):
            def interface_edges(deck):
                return set().union(*(trace_features(start, step, lambda s: s, r)[0] for r in deck))
            with self.subTest(name=name):
                self.assertTrue(interface_edges(before) <= interface_edges(after))
                self.assertEqual(len(after), SLOTS)
                self.assertTrue(all(len(trace) == WIDTH for trace in after))

    def test_deterministic_seeds(self):
        self.assertEqual(generic(".TX", 149), generic(".TX", 149))
        self.assertNotEqual(generic(".TX", 149), generic(".TX", 197))

    def test_exact_hit_identity_cannot_be_traded(self):
        one = [{"workflow": "batch", "seed": 1, "added": ["x", "y"]}]
        two = [{"workflow": "batch", "seed": 1, "added": ["y", "q", "p"]}]
        self.assertFalse(coverage_added(one) <= coverage_added(two))

    def test_forge_cli_reproduces_checked_in_report(self):
        raw = subprocess.check_output([sys.executable, str(ROOT / "valhalla.py"), "forge"], cwd=ROOT)
        report = json.loads(raw)
        frozen = json.loads((ROOT / "experiments/einherjar/forge-report.json").read_text())
        self.assertEqual(report, frozen)
        self.assertEqual(report["retry"]["after"], 14)
        self.assertTrue(report["ready_for_matched_trial"])
        self.assertFalse(any(row["lost"] for row in report["fresh_transfer"]))

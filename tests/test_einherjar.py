import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from einherjar.retry_contract import Spec, State, observe, step
import valhalla

ROOT = Path(__file__).resolve().parents[1]


class EinherjarTests(unittest.TestCase):
    def test_deadline_boundary_and_no_stale_wakeup(self):
        spec = Spec(3, 3)
        state = step(spec, step(spec, State(), "S"), "F")
        self.assertEqual(observe(step(spec, state, "T", 2)), ("waiting", 1))
        self.assertEqual(observe(step(spec, state, "T", 3)), ("running", 2))
        cancelled = step(spec, state, "X")
        self.assertEqual(observe(step(spec, cancelled, "T", 3)), ("cancelled", 1))
        self.assertEqual(observe(step(spec, cancelled, "S")), ("cancelled", 1))

    def test_reservation_opens_after_strategy_freeze(self):
        from einherjar.retry_reserved import RESERVED_SPECS, RESERVED_FAULTS
        order = []
        actual = valhalla._frozen_after_learning

        def train(deck):
            order.append("train")
            return actual(deck)

        def reserved():
            order.append("reserved")
            return RESERVED_SPECS, RESERVED_FAULTS

        with patch.object(valhalla, "_frozen_after_learning", train):
            valhalla.campaign(load_reserved=reserved)
        self.assertEqual(order, ["train", "reserved"])

    def test_materialize_keeps_budget_and_converts_to_real_events(self):
        traces = valhalla.materialize(valhalla.baseline(), Spec(2, 3))
        self.assertEqual(len(traces), valhalla.SLOTS)
        self.assertTrue(all(len(t) == valhalla.WIDTH for t in traces))
        self.assertTrue(all(e["event"] in ".SFKXT" and e["amount"] >= 0 for t in traces for e in t))

    def test_trial_replays_archived_promotion(self):
        raw = subprocess.check_output([sys.executable, "valhalla.py", "trial"], cwd=ROOT, text=True)
        report = json.loads(raw)
        saved = json.loads((ROOT / "experiments/einherjar/retry-report.json").read_text(encoding="utf-8"))
        self.assertEqual(report, saved)
        self.assertEqual(report["training"]["before"], 0)
        self.assertEqual(report["training"]["after"], 12)
        self.assertEqual(report["reserved"]["before"], 4)
        self.assertEqual(report["reserved"]["after"], 12)
        self.assertEqual(report["reserved"]["lost"], [])
        self.assertTrue(report["promoted"])


if __name__ == "__main__":
    unittest.main()

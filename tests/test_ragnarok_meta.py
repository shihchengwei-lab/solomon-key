import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import ragnarok_meta as meta

ROOT = Path(__file__).resolve().parent.parent


class MetaTests(unittest.TestCase):
    def test_bad_method_triggers_new_one_without_manual_turn(self):
        def evaluate(method):
            return {"families": ["x"], "known_hits": 1 + method.arity, "training_hits": 2,
                    "coverage_blocks": 10, "stalled": 1, "development_misses": 3}
        selected, log, stop = meta.meta_search(evaluate=evaluate, limit=4)
        self.assertEqual(len(log), 4)
        self.assertTrue(any(row["parent"] is not None for row in log))
        self.assertIn("two-slot", log[2]["why"])
        self.assertEqual(selected.arity, 2)
        self.assertEqual(stop, "meta-budget")

    def test_stops_with_no_diagnostic_trigger(self):
        def evaluate(_):
            return {"families": [], "known_hits": 1, "training_hits": 1,
                    "coverage_blocks": 0, "stalled": 0, "development_misses": 0}
        _, log, stop = meta.meta_search(evaluate=evaluate)
        self.assertEqual(len(log), 1)
        self.assertEqual(stop, "no-new-method")

    def test_fresh_holdout_only_after_all_arms_freeze(self):
        seen = []
        actual = meta.run_method

        def run(task, *args):
            seen.append(("train", task.name))
            return actual(task, *args)

        def holdout(task):
            seen.append(("judge", task.name))
            return meta.holdout(task)

        with patch.object(meta, "run_method", run):
            meta.final_ragnarok(meta.Method(prefilter=True), load_holdout=holdout)
        self.assertEqual([x[0] for x in seen], ["train"] * 4 + ["judge"] * 2)

    def test_whole_cli_runs_multiple_methods_then_uses_original_gate(self):
        text = subprocess.check_output([sys.executable, "ragnarok_meta.py"], cwd=ROOT, text=True)
        result = json.loads(text)
        self.assertEqual(result, json.loads((ROOT / "docs/ragnarok-meta-report.json").read_text(encoding="utf-8")))
        self.assertEqual(len(result["meta_rounds"]), 6)
        self.assertEqual(result["frozen_challenger"]["arity"], 2)
        self.assertEqual(result["ragnarok"]["selected"], "incumbent")
        self.assertEqual(sum(len(row["lost"]) for row in result["ragnarok"]["scores"].values()), 3)
        self.assertEqual(result["ragnarok"]["new_mechanisms"], [])


if __name__ == "__main__":
    unittest.main()

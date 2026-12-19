import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import valhalla

ROOT = Path(__file__).resolve().parent.parent


class ValhallaTests(unittest.TestCase):
    def test_retains_baseline_on_tie_or_regression(self):
        baseline = {"wrong1": (False, 8), "wrong2": (False, None), "correct": (True, None)}
        self.assertFalse(valhalla.wins(baseline, baseline))
        self.assertFalse(valhalla.wins({**baseline, "wrong1": (False, None), "wrong2": (False, 1)}, baseline))
        self.assertFalse(valhalla.wins({**baseline, "wrong1": (False, 1), "correct": (True, 2)}, baseline))
        self.assertTrue(valhalla.wins({**baseline, "wrong2": (False, 12)}, baseline))
        self.assertTrue(valhalla.wins({**baseline, "wrong1": (False, 5)}, baseline))

    def test_holdout_used_only_after_selection_and_no_retry(self):
        calls = []

        def score(profile, phase):
            calls.append((profile, phase))
            return {"wrong": (False, (4 - len(profile)) if phase == "train" else 4)}

        result = valhalla.duel(score, lambda _: self.fail("unchanged holdout must not advance"))
        self.assertEqual(len(result["rounds"]), 2)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["selected_profile"], ())
        self.assertEqual([phase for _, phase in calls][-2:], ["holdout", "holdout"])
        self.assertNotIn("holdout", [phase for _, phase in calls][:-2])
        self.assertEqual(calls[-1][0], result["contender_profile"])

    def test_failed_original_bench_vetoes_a_holdout_win(self):
        def score(profile, phase):
            return {"wrong": (False, 4 - len(profile))}

        result = valhalla.duel(score, lambda _: {"passed": False})
        self.assertFalse(result["accepted"])
        self.assertEqual(result["selected_profile"], ())

    def test_fixed_budget_and_determinism(self):
        schema = {"fields": {"sessions": {"type": "list", "min_size": 0, "max_size": 3,
                  "of": {"type": "tuple", "items": [{"type": "int", "min": 0, "max": 9}] * 2}}}}
        gen = valhalla.make_generator(("touching", "spread"))
        self.assertEqual(gen(schema, 0, 4), [])
        rows = gen(schema, 8, 4)
        self.assertEqual(rows, gen(schema, 8, 4))
        self.assertEqual(len(rows), 8)
        self.assertTrue(any(a[1] == b[0] for row in rows for a, b in zip(
            row["sessions"], row["sessions"][1:])))

    def test_cli_trial_then_draw(self):
        def cli(*args):
            return subprocess.check_output([sys.executable, "valhalla.py", *map(str, args)],
                                           cwd=ROOT, text=True)

        with tempfile.TemporaryDirectory() as tmp:
            report_path = Path(tmp) / "report.json"
            result = json.loads(cli("trial", "--out", report_path))
            self.assertEqual(result, json.loads(report_path.read_text(encoding="utf-8")))
            self.assertTrue(result["accepted"])
            self.assertTrue(result["original_benchmark"]["passed"])
            self.assertEqual(result["selected_profile"], ["touching", "spread"])
            self.assertEqual(result["holdout"]["contender"]["caught"], 23)
            self.assertEqual(result["holdout"]["contender"]["false_alarms"], 0)
            schema_path = Path(tmp) / "schema.json"
            schema_path.write_text('{"fields":{"x":{"type":"int","min":0,"max":12}}}', encoding="utf-8")
            drawn = json.loads(cli("draw", report_path, schema_path, "--n", 4))
            self.assertEqual(len(drawn), 4)
            self.assertTrue(all(0 <= item["x"] <= 12 for item in drawn))


if __name__ == "__main__":
    unittest.main()

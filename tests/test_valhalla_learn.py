import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import valhalla_learn as learn

ROOT = Path(__file__).resolve().parent.parent


class LearningTests(unittest.TestCase):
    def test_extracts_an_offset_not_in_bundled_training(self):
        case = learn.Case("example", {"a": (3, 14), "b": (9, 30)},
                          lambda x, y: y <= x + 11, lambda x, y: y < x + 11)
        evidence, probes = learn.mine(case)
        self.assertEqual(evidence, {(1, 11): 12, (1, -11): 12})
        self.assertLessEqual(probes, learn.MAX_SEARCH)
        gen = learn.make_generator(((1, 11),))
        schema = learn.schema_for(case)
        rows = gen(schema, 16, 7)
        self.assertEqual(rows, gen(schema, 16, 7))
        self.assertEqual(len(rows), 16)
        self.assertTrue(any(row["b"] == row["a"] + 11 for row in rows))

    def test_reserved_suite_loads_after_training_only_once(self):
        order = []
        cases = learn.training_cases()

        def search(given):
            order.append("train")
            self.assertEqual([(c.name, c.fields) for c in given], [(c.name, c.fields) for c in cases])
            return ((1, 7),), {}

        def load():
            order.append("reserved")
            return cases

        with patch.object(learn, "search", search):
            learn.run(load_holdout=load, regression=lambda _: {"passed": False})
        self.assertEqual(order, ["train", "reserved"])

    def test_cli_rejects_regression_and_draw_uses_incumbent(self):
        def cli(*args):
            return subprocess.check_output([sys.executable, "valhalla_learn.py", *map(str, args)],
                                           cwd=ROOT, text=True)

        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "learn.json"
            result = json.loads(cli("trial", "--out", report))
            self.assertEqual(result["transfer"]["baseline"]["caught"], 10)
            self.assertEqual(result["transfer"]["contender"]["caught"], 16)
            self.assertTrue(result["original_gate"]["full"]["passed"])
            self.assertEqual(len(result["original_gate"]["compact"]["holdout"]["missed"]), 1)
            self.assertFalse(result["accepted"])
            self.assertEqual(result["selected_relations"], [])
            schema = learn.schema_for(learn.training_cases()[1])
            path = Path(tmp) / "schema.json"
            path.write_text(json.dumps(schema), encoding="utf-8")
            self.assertEqual(json.loads(cli("draw", report, path)),
                             learn.make_generator(())(schema, learn.BUDGET, 0))


if __name__ == "__main__":
    unittest.main()

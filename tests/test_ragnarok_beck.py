import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import ragnarok_beck as duel

ROOT = Path(__file__).resolve().parent.parent


class BeckTests(unittest.TestCase):
    def test_rejects_smaller_behavior_change(self):
        base = "def f(x):\n    return x + 1\n"
        bad = "def f(x):\n    return x\n"
        rows = [({"x": 3}, True)]
        expected = [duel._observation(duel._load_func(base, "f"), rows[0][0])]
        self.assertLess(duel.size(bad), duel.size(base))
        with patch.object(duel, "proposals", return_value=[("bad", bad)]):
            result, _ = duel.search(base, lambda code: duel.check(code, "f", rows, expected, []))
        self.assertEqual(result, base)

    def test_rechecks_explicit_errors_and_output_type(self):
        a = "def f(x):\n    if x < 0:\n        raise ValueError('outside')\n    return True\n"
        b = "def f(x):\n    return 1\n"
        func = duel._load_func(a, "f")
        for args, valid in (({"x": -1}, False), ({"x": 1}, True)):
            result = duel.check(b, "f", [(args, valid)], [duel._observation(func, args)], [])
            self.assertEqual(result["reason"], "行為不同")

    def test_safe_rewrites_can_chain(self):
        code = """def f(x):
    if x == 1:
        return True
    if x == 2:
        return True
    return False
"""
        rows = [({"x": x}, True) for x in range(4)]
        f = duel._load_func(code, "f")
        expected = [duel._observation(f, row) for row, _ in rows]
        evaluate = lambda src: duel.check(src, "f", rows, expected, [])
        result, history = duel.search(code, evaluate)
        self.assertLess(duel.size(result), duel.size(code))
        self.assertIsNone(evaluate(result))
        self.assertLessEqual(sum(row["tested"] for row in history), duel.MAX_TRIALS)

    def test_nonoverlapping_train_and_final_inputs(self):
        from examples.vassago import contract as bench
        for name, spec in bench.PROBLEMS.items():
            c = bench._load(bench.BASE / name / "contract.py", f"verify_{name}")
            train, final = (duel._rows(name, spec, c, final=p) for p in (False, True))
            keys = lambda data: {json.dumps(i, sort_keys=True) for i, _ in data}
            self.assertFalse(keys(train) & keys(final), name)

    def test_cli_matches_published_replay(self):
        raw = subprocess.check_output([sys.executable, "ragnarok_beck.py", "--json"], cwd=ROOT, text=True)
        result = json.loads(raw)
        expected = json.loads((ROOT / "docs/ragnarok-beck-report.json").read_text(encoding="utf-8"))
        self.assertEqual(result, expected)
        self.assertEqual(result["tally"], {"beck": 0, "zagan": 5, "tie": 0, "ineligible": 0})
        self.assertTrue(all(row["zagan"]["accepted"] for row in result["bench"].values()))


if __name__ == "__main__":
    unittest.main()

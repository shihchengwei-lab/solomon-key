import json
from pathlib import Path
import unittest

from experiments.role_ab.specimens import SPECIMENS
from tools.role_ab import grade, prompt, replay

ROOT = Path(__file__).resolve().parents[1]


class RoleABTests(unittest.TestCase):
    def test_only_role_line_differs_in_each_prompt(self):
        for case in SPECIMENS:
            a, b = (prompt(case, arm).splitlines() for arm in ("A", "B"))
            self.assertEqual(len(a), len(b))
            self.assertEqual([i for i, (x, y) in enumerate(zip(a, b)) if x != y], [1])
            self.assertEqual(a[1], b[1].replace(" Ken Thompson", "馬巴斯"))

    def test_judge_rejects_a_known_wrong_answer(self):
        case = SPECIMENS[0]
        outcome = grade(case, "def stock_levels(ops):\n    return []\n")
        self.assertEqual(outcome["status"], "fail")

    def test_input_mutation_guard_is_common(self):
        case = SPECIMENS[0]
        outcome = grade(case, "def stock_levels(ops):\n    ops.clear()\n    return []\n")
        self.assertEqual(outcome["status"], "fail")
        self.assertTrue(any("modified input" in r for r in outcome["reason"]))

    def test_first_answers_replay_against_the_archived_same_judge(self):
        expected = json.loads((ROOT / "experiments/role_ab/report.json").read_text(encoding="utf-8"))
        self.assertEqual(replay(), expected)
        self.assertEqual(expected["pair_outcomes"], {"A": 0, "B": 0, "tie": 3, "inconclusive": 0})
        self.assertTrue(all(a["status"] == "pass" for v in expected["pairs"].values() for a in v["arms"].values()))


if __name__ == "__main__":
    unittest.main()

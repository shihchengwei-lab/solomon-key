import itertools
import json
from pathlib import Path
import subprocess
import sys
import unittest

import ragnarok_lamport as match

ROOT = Path(__file__).resolve().parent.parent


class LamportTests(unittest.TestCase):
    def test_shortest_witnesses_and_different_choices(self):
        q = match.questions()
        self.assertEqual(q["after_agree"]["witness"]["tosses"], (match.SHENG,) * 3 + (match.YIN,))
        self.assertEqual(q["window"]["witness"]["tosses"], (match.XIAO,) * 9 + (match.YIN,))
        self.assertEqual(q["after_agree"]["witness"]["left"], match.AGREE)
        self.assertEqual(q["after_agree"]["witness"]["right"], match.DENY)
        self.assertEqual(q["window"]["witness"]["left"], match.PENDING)
        self.assertEqual(q["window"]["witness"]["right"], match.DENY)
        self.assertEqual(set(match.questions(window="all-tosses")), {"after_agree"})
        self.assertFalse(match.questions(window="all-tosses", after_agree="stop"))
        incumbent = match.Policy("all-tosses", "stop")
        self.assertIsNone(match.earliest_difference(incumbent, incumbent))

    def test_counted_window_and_state_table(self):
        for policy in match.variants():
            compiled = match.table(policy)
            rows = compiled["states"]
            self.assertLess(len(rows), 150)
            for row in rows:
                self.assertLessEqual(row["counted"], match.LIMIT)
                self.assertLessEqual(row["streak"], 3)
                self.assertEqual(set(row["on"]), set(match.EVENTS))
            for steps in itertools.product(match.EVENTS, repeat=5):
                index = compiled["start"]
                for event in steps:
                    index = rows[index]["on"][event]
                self.assertEqual(rows[index]["verdict"], policy.outcome(steps))

    def test_compile_requires_both_choices(self):
        missing = subprocess.run([sys.executable, "ragnarok_lamport.py", "compile",
                                  "--window", "all-tosses"], cwd=ROOT, capture_output=True)
        self.assertNotEqual(missing.returncode, 0)
        valid = subprocess.check_output([sys.executable, "ragnarok_lamport.py", "compile",
                                         "--window", "all-tosses", "--after-agree", "stop"],
                                        cwd=ROOT, text=True)
        self.assertEqual(json.loads(valid)["policy"], {"window": "all-tosses", "after_agree": "stop"})

    def test_entire_bounded_replay_matches_the_published_report(self):
        expected = json.loads((ROOT / "docs/ragnarok-lamport-report.json").read_text(encoding="utf-8"))
        result = match.campaign()
        self.assertEqual(json.loads(json.dumps(result)), expected)
        self.assertEqual(result["dantalion"]["cases"], 88573)
        self.assertTrue(result["dantalion"]["matched"])
        self.assertTrue(result["provisional"])


if __name__ == "__main__":
    unittest.main()

"""Contract tests for post-transition suffix planning."""
import unittest

from experiments.actor_fuzzing import planner, suffix
from experiments.actor_fuzzing.compare import edges_seen


def board():
    return {
        "alphabet": ".abc",
        "model": {
            "start": 0,
            "edges": {
                0: {".": 0, "a": 1, "b": 0, "c": 0},
                1: {".": 1, "a": 1, "b": 2, "c": 0},
                2: {".": 2, "a": 1, "b": 2, "c": 3},
                3: {".": 3, "a": 1, "b": 2, "c": 0},
            },
            "observe": {0: "idle", 1: "idle", 2: "idle", 3: "done"},
        },
    }


class SuffixPlannerTest(unittest.TestCase):
    def test_shortest_suffix(self):
        model = board()["model"]
        self.assertEqual(suffix.witnesses(model, "abc")[0][1], "bc")
        self.assertEqual(suffix.witnesses(model, "abc")[1][0], "bc")
        self.assertNotIn(1, suffix.witnesses(model, "abc", limit=1)[0])
        self.assertNotIn(3, suffix.witnesses(model, "abc")[0])

    def test_preserves_edges_and_budget(self):
        task = board()
        for seed in (11, 37):
            base = planner.plan_task(task, seed)
            deck = suffix.plan_task(task, seed)
            self.assertEqual(14, len(deck))
            self.assertTrue(all(0 < len(w) <= 12 for w in deck))
            self.assertLessEqual(sum(a != b for a, b in zip(base, deck)), 4)
            self.assertTrue(edges_seen(task["model"], base) <= edges_seen(task["model"], deck))
            self.assertEqual(suffix.plan_task(task, seed), deck)

    def test_without_aliases_keeps_incumbent(self):
        task = board()
        task["model"]["observe"] = {s: str(s) for s in task["model"]["edges"]}
        self.assertEqual(suffix.plan_task(task, 11), planner.plan_task(task, 11))


if __name__ == "__main__":
    unittest.main()

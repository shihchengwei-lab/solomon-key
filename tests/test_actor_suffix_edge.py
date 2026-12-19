"""Toy multi-alternative suffix scheduling tests."""
import unittest

from experiments.actor_fuzzing import planner, suffix_edge
from experiments.actor_fuzzing.compare import edges_seen


def board():
    return {
        "alphabet": ".abc",
        "model": {
            "start": 0,
            "edges": {
                0: {".": 0, "a": 0, "b": 0, "c": 1},
                1: {".": 1, "a": 3, "b": 1, "c": 2},
                2: {".": 2, "a": 2, "b": 3, "c": 0},
                3: {".": 3, "a": 3, "b": 3, "c": 0},
            },
            "observe": {0: "idle", 1: "idle", 2: "idle", 3: "done"},
        },
    }


class SuffixEdgeTest(unittest.TestCase):
    def test_broad_suffix(self):
        cuts = suffix_edge.witnesses(board()["model"], "abc")[0]
        self.assertEqual(cuts["a"], (1,))
        self.assertEqual(cuts["b"], (2,))
        self.assertEqual(cuts["ab"], (1, 2))

    def test_preserves_edges_and_budget(self):
        task = board()
        for seed in (11, 37):
            base = planner.plan_task(task, seed)
            deck = suffix_edge.plan_task(task, seed)
            self.assertEqual(14, len(deck))
            self.assertTrue(all(0 < len(w) <= 12 for w in deck))
            self.assertLessEqual(sum(a != b for a, b in zip(base, deck)), 4)
            self.assertTrue(edges_seen(task["model"], base) <= edges_seen(task["model"], deck))
            self.assertEqual(suffix_edge.plan_task(task, seed), deck)


if __name__ == "__main__":
    unittest.main()

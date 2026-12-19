"""Behavior coverage checks for a fresh reference deck."""
import unittest

from experiments.actor_fuzzing import behavior_deck
from experiments.actor_fuzzing.compare import edges_seen, observe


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
        "resources": {"a": "left", "b": "right", "c": "left"},
        "resource_observations": {
            "left": {0: False, 1: True, 2: True, 3: True},
            "right": {0: False, 1: False, 2: True, 3: False},
        },
    }


class SuffixDeckTest(unittest.TestCase):
    def test_deck_exercises_multiply_prepared_outgoing_edges(self):
        task = board()
        model = task["model"]
        deck, baseline, selected = behavior_deck._pack(task, 111)
        self.assertTrue(baseline[1])
        self.assertTrue(all(not (a & ~b) for a, b in zip(baseline[1:], selected[1:])))
        self.assertEqual(len(deck), 14)
        self.assertTrue(all(0 < len(w) <= 12 and set(w) <= set(task["alphabet"]) for w in deck))
        self.assertTrue({(2, e) for e in "abc"} <= edges_seen(model, deck))
        self.assertTrue(any("done" in observe(model, w) for w in deck))
        self.assertEqual(behavior_deck.plan_task(task, 111), deck)

    def test_already_fully_observable(self):
        task = board()
        task["model"]["observe"] = {s: s for s in range(4)}
        deck = behavior_deck.plan_task(task, 15)
        self.assertEqual(len(deck), 14)
        self.assertEqual(len(edges_seen(task["model"], deck)), 12)


if __name__ == "__main__":
    unittest.main()

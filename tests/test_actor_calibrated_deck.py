"""Behavior checks for normalized multi-object probes."""
import unittest
from experiments.actor_fuzzing import calibrated_deck
from experiments.actor_fuzzing.compare import edges_seen

def board():
    return {"alphabet": ".abcd", "model": {"start": 0,
            "edges": {s: {".": s, "a": s | 1, "b": s | 2, "c": s & ~2, "d": s & ~1}
                      for s in range(4)},
            "observe": {s: str(s) for s in range(4)}},
            "resources": {"a": "left", "b": "right", "c": "right", "d": "left"},
            "resource_observations": {"left": {s: bool(s & 1) for s in range(4)},
                                     "right": {s: bool(s & 2) for s in range(4)}},
            "actions": {"a": "fill", "b": "fill", "c": "empty", "d": "empty"}}

class InteractionDeckTest(unittest.TestCase):
    def test_prepared_noops(self):
        task = board()
        deck = calibrated_deck.plan_task(task, 17)
        self.assertEqual(len(deck), 14)
        self.assertTrue(all(0 < len(w) <= 12 and set(w) <= set(task["alphabet"]) for w in deck))
        self.assertEqual(deck, calibrated_deck.plan_task(task, 17))
        self.assertTrue({(3, "a"), (3, "b"), (3, "c"), (3, "d")}
                        <= edges_seen(task["model"], deck))

    def test_without_projections(self):
        task = board()
        task.pop("resource_observations")
        deck = calibrated_deck.plan_task(task, 17)
        prepared = calibrated_deck.prepare(task, [deck, deck])
        self.assertEqual(calibrated_deck.pick(prepared, (3, 2, 2, 2, 8)),
                         calibrated_deck.pick(prepared, (3, 2, 2, 2, 8)))
        self.assertTrue({(3, "a"), (3, "b")} <= edges_seen(task["model"], deck))

if __name__ == "__main__":
    unittest.main()

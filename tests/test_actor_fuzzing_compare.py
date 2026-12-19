import unittest

from experiments.actor_fuzzing import compare, reading_room


class ActorOracleTests(unittest.TestCase):
    def test_total_is_identical_at_every_step_but_ownership_is_not(self):
        case = compare.witness()
        self.assertEqual(case["counts"], [1, 2, 1, 2])
        self.assertEqual(case["reference"][-1], ["C", "B"])
        self.assertEqual(case["wrong"][-1], ["A", "C"])

    def test_renaming_state_ids_is_not_a_behavior_difference(self):
        tasks, panels = reading_room.fixtures()
        original = tasks["reading-room"]["model"]
        control = next(x["model"] for x in panels["reading-room"] if x["family"] is None)
        for trace in ("", "ABaC", "abcCBBb"):
            self.assertEqual(compare.observe(control, trace), compare.observe(original, trace))

    def test_invalid_deck_cannot_be_scored(self):
        task = {"alphabet": ".AB"}
        for deck in (["A"] * 13, ["A"] * 13 + ["Z"], ["A" * 13] * 14):
            with self.subTest(deck=deck), self.assertRaises(ValueError):
                compare.submit(lambda task, seed: deck, task, 1)


if __name__ == "__main__":
    unittest.main()

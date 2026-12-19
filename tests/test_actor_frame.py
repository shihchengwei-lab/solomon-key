"""Unit tests for the toy-workflow frame planner."""
import unittest

from goetia import bathin
from experiments.actor_fuzzing import frame, planner
from experiments.actor_fuzzing.compare import edges_seen


def board():
    def step(state, e):
        if e == ".":
            return state
        mask, bell = state // 2, state % 2
        what = 1 if e in "abXY" else 2
        if e in "acXY":
            mask |= what
        else:
            mask &= ~what
        return mask * 2 + (1 - bell)

    alphabet = ".abcdXYZ"
    return {
        "alphabet": alphabet,
        "model": {
            "start": 0,
            "edges": {s: {e: step(s, e) for e in alphabet} for s in range(8)},
            "observe": {s: str(s) for s in range(8)},
        },
        "actors": {e: "first" if e in "acY" else "second" for e in alphabet if e != "."},
        "resources": {e: "red" if e in "abXY" else "green" for e in alphabet if e != "."},
        "actions": {e: "fill" if e in "acXY" else "empty" for e in alphabet if e != "."},
        "resource_observations": {
            "red": {s: bool(s & 2) for s in range(8)},
            "green": {s: bool(s & 4) for s in range(8)},
        },
    }


class FramePlannerTest(unittest.TestCase):
    def test_budget_and_both_incumbent_edges(self):
        task = board()
        for seed in (1, 723):
            actors = planner.plan_task(task, seed)
            base = bathin.plan_task(task, seed, engine="python")
            candidate = frame.plan_task(task, seed)
            self.assertEqual(len(candidate), 14)
            self.assertTrue(all(0 < len(w) <= 12 and set(w) <= set(task["alphabet"])
                                for w in candidate))
            self.assertLessEqual(sum(a != b for a, b in zip(candidate, actors)), 4)
            self.assertNotEqual(candidate, actors)
            for incumbent in (base, actors):
                self.assertTrue(edges_seen(task["model"], incumbent)
                                <= edges_seen(task["model"], candidate))
            self.assertEqual(candidate, frame.plan_task(task, seed))

    def test_missing_resource_metadata_keeps_actors(self):
        task = board()
        task.pop("resources")
        self.assertEqual(frame.plan_task(task, 7), planner.plan_task(task, 7))

    def test_shared_bell_can_change_during_a_local_operation(self):
        task = board()
        candidate = frame.plan_task(task, 1)
        seen = edges_seen(task["model"], candidate)
        self.assertTrue(any((before & 4) and e in "abXY" and
                            task["model"]["edges"][before][e] % 2 != before % 2
                            for before, e in seen))


if __name__ == "__main__":
    unittest.main()

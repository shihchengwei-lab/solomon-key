"""Functional tests for actor-conditioned reservation paths."""

from copy import deepcopy
import unittest
from unittest.mock import patch

from experiments.actor_fuzzing import planner

TASK = {
    "alphabet": ".ABXY",
    "actors": {"A": "one", "B": "two", "X": "one", "Y": "two"},
    "actions": {"A": "reserve", "B": "reserve", "X": "release", "Y": "release"},
    "model": {
        "start": "free",
        "observe": {"free": 0, "one": 1, "two": 1},
        "edges": {
            "free": {".": "free", "A": "one", "B": "two", "X": "free", "Y": "free"},
            "one": {".": "one", "A": "one", "B": "one", "X": "free", "Y": "one"},
            "two": {".": "two", "A": "two", "B": "two", "X": "two", "Y": "free"},
        },
    },
}


def coverage(task, deck):
    pairs = set()
    m = task["model"]
    for word in deck:
        state = m["start"]
        for event in word:
            if event != ".":
                pairs.add((state, event))
            state = m["edges"][state][event]
    return pairs


class ActorPlannerTests(unittest.TestCase):
    def test_holds_release_fixed_and_compares_same_with_cross_actor(self):
        incumbent = ["AX.........."] * 14
        with patch.object(planner.bathin, "plan_task", return_value=incumbent) as baseline:
            actual = planner.plan_task(TASK, 5)
            baseline.assert_called_once_with(TASK, 5, engine="python")
        self.assertEqual(len(actual), 14)
        self.assertTrue(all(len(word) == 12 for word in actual))
        self.assertLessEqual(sum(a != b for a, b in zip(incumbent, actual)), 4)
        self.assertLessEqual(coverage(TASK, incumbent), coverage(TASK, actual))
        self.assertTrue(any("AY" in word.replace(".", "") for word in actual))
        self.assertIn("AX..........", actual)

    def test_no_actor_information_uses_exact_flat_baseline(self):
        task = {k: v for k, v in TASK.items() if k not in {"actors", "actions"}}
        self.assertEqual(planner.plan_task(task, 17),
                         planner.bathin.plan_task(task, 17, engine="python"))

    def test_unpadded_public_table_returns_only_its_own_events(self):
        task = deepcopy(TASK)
        task["alphabet"] = task["alphabet"].replace(".", "")
        for row in task["model"]["edges"].values():
            del row["."]
        task_before = deepcopy(task)
        a = planner.plan_task(task, 23)
        b = planner.plan_task(task, 23)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 14)
        self.assertTrue(all(1 <= len(word) <= 12 and set(word) <= set(task["alphabet"]) for word in a))
        self.assertEqual(task, task_before)


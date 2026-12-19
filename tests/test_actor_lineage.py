"""Functional tests for independent actor lineage per resource."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from experiments.actor_fuzzing import lineage, planner
from test_actor_fuzzing import TASK, coverage


class LineageTests(unittest.TestCase):
    def test_directs_repeated_handoffs_and_follows_up(self):
        task = deepcopy(TASK)
        task["resources"] = {e: "seat" for e in task["actors"]}
        incumbent = ["AXBY........"] * 14
        with patch.object(lineage.bathin, "plan_task", return_value=incumbent):
            deck = lineage.plan_task(task, 11)
            self.assertEqual(deck, lineage.plan_task(task, 11))
        tags, _ = lineage.schema(task)
        self.assertTrue(any(lineage.trace(task, tags, word)[2].get("seat", 0) >= 3 for word in deck))
        self.assertTrue(any(any(mark[4] for mark in lineage.trace(task, tags, word)[3][1])
                            for word in deck))
        self.assertEqual(len(deck), 14)
        self.assertTrue(all(len(word) <= 12 for word in deck))
        self.assertLessEqual(sum(a != b for a, b in zip(incumbent, deck)), 4)
        self.assertLessEqual(coverage(task, incumbent), coverage(task, deck))

    def test_unrelated_resource_switches_do_not_extend_the_same_lineage(self):
        task = deepcopy(TASK)
        task["resources"] = {"A": "seating", "B": "seating", "X": "booking", "Y": "booking"}
        tags, _ = lineage.schema(task)
        _, _, counts, row = lineage.trace(task, tags, "AXBYAX")
        self.assertEqual(counts, {"seating": 2, "booking": 2})
        self.assertFalse(row[1])

    def test_unannotated_falls_back_to_r1(self):
        with patch.object(planner, "plan_task", return_value=["fallback"]) as prior:
            self.assertEqual(lineage.plan_task(TASK, 29), ["fallback"])
        prior.assert_called_once_with(TASK, 29)


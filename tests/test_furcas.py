import unittest
from unittest.mock import patch

from experiments.furcas import _fields, _obligations, _shortest, plan_task


TASK = {
    "alphabet": ".AB",
    "model": {
        "start": "empty",
        "edges": {
            "empty": {".": "empty", "A": "ready", "B": "empty"},
            "ready": {".": "ready", "A": "ready", "B": "done"},
            "done": {".": "done", "A": "done", "B": "done"},
        },
        "observe": {
            "empty": '{"ready":false,"done":false}',
            "ready": '{"ready":true,"done":false}',
            "done": '{"ready":true,"done":true}',
        },
    },
}


class FurcasTests(unittest.TestCase):
    def test_finds_context_dependent_noop_and_excludes_unrelated_field(self):
        m = TASK["model"]
        paths = _shortest(m["edges"], m["start"], "AB", 12)
        got = _obligations(m["edges"], m["observe"], "AB", paths)
        self.assertEqual(got["empty", "B", "done"], 2)
        self.assertNotIn(("empty", "B", "ready"), got)
        self.assertNotIn(("ready", "B", "done"), got)

    def test_observations_accept_structured_or_opaque_values(self):
        self.assertEqual(_fields('[3,false,2]'), {0: 3, 1: False, 2: 2})
        self.assertEqual(_fields('seated'), {0: 'seated'})

    def test_planner_keeps_budget_and_pins_python_incumbent(self):
        baseline = [".A" * 6] * 14
        with patch("experiments.furcas.bathin.plan_task", return_value=baseline) as source:
            candidate = plan_task(TASK, 7)
            source.assert_called_once_with(TASK, 7, engine="python")
            self.assertEqual(candidate, plan_task(TASK, 7))
        self.assertEqual(baseline, [".A" * 6] * 14)
        self.assertEqual(len(candidate), 14)
        self.assertTrue(all(len(w) == 12 and set(w) <= set(".AB") for w in candidate))
        self.assertLessEqual(sum(a != b for a, b in zip(baseline, candidate)), 4)
        self.assertTrue(any(word.startswith("B") for word in candidate))


if __name__ == "__main__":
    unittest.main()


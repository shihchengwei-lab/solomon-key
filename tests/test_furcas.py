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



    def test_never_removes_an_incumbent_real_state_event(self):
        # The one unique trace exercises B *after* A; all others overlap.
        # Spending a redundant slot on a new B probe must preserve that edge,
        # excluding identity padding, which is never a behavioral obligation.
        baseline = ["AB.........."] + ["A..........."] * 13
        m = TASK["model"]

        def coverage(deck):
            from experiments.furcas import _pairs

            return set().union(*(set(_pairs(m["edges"], m["start"], word.replace(".", ""))) for word in deck))

        with patch("experiments.furcas.bathin.plan_task", return_value=baseline):
            for seed in (0, 2, 19):
                candidate = plan_task(TASK, seed)
                self.assertLessEqual(coverage(baseline), coverage(candidate))
                self.assertTrue(coverage(candidate) - coverage(baseline))
                self.assertLessEqual(sum(a != b for a, b in zip(baseline, candidate)), 4)



    def test_boundary_compares_the_same_action_in_adjacent_contexts(self):
        from experiments.furcas import _boundaries

        m = TASK["model"]
        paths = _shortest(m["edges"], m["start"], "AB", 12)
        marks = _boundaries(m["edges"], m["observe"], "AB", paths)
        self.assertIn(("B", "done", "ready", "stays", "changes"), marks["empty", "B"])
        self.assertIn(("B", "done", "ready", "changes", "stays"), marks["ready", "B"])
        self.assertFalse(any(mark[1] == "ready" for pair, marks_ in marks.items()
                             if pair[1] == "B" for mark in marks_))


    def test_planner_probes_blocked_action_then_witnesses_the_same_field(self):
        baseline = ["AB.........."] * 14
        with patch("experiments.furcas.bathin.plan_task", return_value=baseline):
            candidate = plan_task(TASK, 19)
        # B alone in empty must not set done; after A, B must set the same
        # field. The witness requires both uses within one trace.
        self.assertTrue(any(w.startswith("B") and "B" in w.partition("A")[2]
                            for w in candidate))
        self.assertIn("AB..........", candidate)


    def test_delayed_contrast_needs_suffix_and_is_retained(self):
        from experiments.furcas import _delayed_hits, _distinguish, _public_contrasts

        task = {
            "alphabet": ".XYR",
            "model": {
                "start": "start",
                "observe": {"start": "idle", "armed": "ready",
                            "empty": "ready", "done": "done"},
                "edges": {
                    "start": {".": "start", "X": "armed", "Y": "start", "R": "empty"},
                    "armed": {".": "armed", "X": "armed", "Y": "done", "R": "start"},
                    "empty": {".": "empty", "X": "armed", "Y": "start", "R": "start"},
                    "done": {".": "done", "X": "done", "Y": "done", "R": "start"},
                },
            },
        }
        m = task["model"]
        alternatives = _public_contrasts(m)
        self.assertFalse(any(event == "." for _, event in alternatives))
        self.assertEqual(_delayed_hits(m, alternatives, "X..Y"),
                         _delayed_hits(m, alternatives, "XY"))
        key = ("start", "X", "empty")
        self.assertNotIn(key, _delayed_hits(m, alternatives, "X"))
        self.assertNotIn(key, _delayed_hits(m, alternatives, "XRY"))
        self.assertIn(key, _delayed_hits(m, alternatives, "XY"))
        self.assertEqual(_distinguish(m, key[:2], key[2], "XYR", 1), "Y")
        self.assertIsNone(_distinguish(m, key[:2], key[2], "XYR", 0))

        def hits(deck):
            return set().union(*(_delayed_hits(m, alternatives, word) for word in deck))

        original = ["XY.........."] + ["X..........."] * 13
        with patch("experiments.furcas.bathin.plan_task", return_value=original):
            for seed in (1, 7, 31):
                candidate = plan_task(task, seed)
                self.assertLessEqual(hits(original), hits(candidate))
                self.assertLessEqual(sum(a != b for a, b in zip(original, candidate)), 4)

if __name__ == "__main__":
    unittest.main()


import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import ragnarok_seasons as seasons
from experiments.season_tasks import pair

ROOT = Path(__file__).resolve().parents[1]


class SeasonTests(unittest.TestCase):
    def test_checkpoint_resumes_as_if_it_never_stopped(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "carry.json"
            observed = []

            def after_each(row):
                on_disk = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(on_disk["done"], row["season"])
                observed.append(row["season"])

            seasons.execute(path, 1, on_season=after_each)
            resumed = seasons.execute(path, 3, resume=True, on_season=after_each)
            straight = seasons.execute(Path(temp) / "straight.json", 3)
            self.assertEqual(observed, [1, 2, 3])
            self.assertEqual(resumed, straight)

    def test_next_season_uses_only_previous_panel_for_development(self):
        seen = []
        evaluate = seasons._evaluate

        def logged(tasks, contenders):
            seen.append((tuple(t.name for t in tasks), len(contenders)))
            return evaluate(tasks, contenders)

        with patch.object(seasons, "_evaluate", logged):
            first = seasons.advance(seasons.cold_start())
            seasons.advance(first)
        self.assertEqual(seen, [
            (("print-queue", "packing-table"), 3), (("s01-serial", "s01-branching"), 2),
            (("s01-serial", "s01-branching"), 3), (("s02-serial", "s02-branching"), 2),
        ])

    def test_committed_checkpoint_is_valid_and_all_50_panels_are_distinct(self):
        state = json.loads((ROOT / "docs/ragnarok-seasons-checkpoint.json").read_text(encoding="utf-8"))
        seasons.validate_state(state)
        summary = json.loads((ROOT / "docs/ragnarok-seasons-summary.json").read_text(encoding="utf-8"))
        self.assertEqual(seasons.summarize(state), summary)
        self.assertEqual(state["done"], 50)
        graphs = {(task.states, tuple(sorted(task.transitions.items())))
                  for n in range(1, 51) for task in pair(n)}
        self.assertEqual(len(graphs), 100)
        self.assertEqual(state["promotions"], [])
        self.assertEqual(sum(r["added"] > r["lost"] for r in state["history"]), 48)

    def test_existing_checkpoint_is_never_overwritten_without_resume(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "checkpoint.json"
            path.write_text("existing", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                seasons.execute(path, 1)
            self.assertEqual(path.read_text(encoding="utf-8"), "existing")


if __name__ == "__main__":
    unittest.main()

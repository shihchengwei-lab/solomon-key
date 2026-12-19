import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import ragnarok_coop as coop
import ragnarok_lamport as lamport

ROOT = Path(__file__).resolve().parent.parent


class CooperationTests(unittest.TestCase):
    def test_waits_for_explicit_choices(self):
        inspect = subprocess.check_output([sys.executable, "ragnarok_coop.py", "inspect"],
                                          cwd=ROOT, text=True)
        self.assertEqual(json.loads(inspect)["status"], "awaiting_choices")
        incomplete = subprocess.run([sys.executable, "ragnarok_coop.py", "verify", "--window", "all-tosses"],
                                    cwd=ROOT, capture_output=True)
        self.assertNotEqual(incomplete.returncode, 0)

    def test_two_short_witnesses_cover_every_other_policy(self):
        for policy in lamport.variants():
            probes = coop.distinguishing_examples(policy)
            self.assertEqual(len(probes), 2)
            covered = {name for probe in probes for name in probe["rejects"]}
            self.assertEqual(covered, {coop.label(p) for p in lamport.variants() if p != policy})
            examples = [({"tosses": x["tosses"]}, x["expected"]) for x in probes]
            self.assertTrue(coop._example_only(policy, examples))
            self.assertEqual([coop.label(p) for p in lamport.variants() if coop._example_only(p, examples)],
                             [coop.label(policy)])

    def test_tool_crash_is_not_counted_as_policy_rejection(self):
        with patch.object(coop.vassago, "trial", return_value={"loaded": False, "load_error": "fixture"}):
            with self.assertRaisesRegex(RuntimeError, "fixture"):
                coop._run_trials(lamport.Policy("all-tosses", "stop"), [])

    def test_full_handoff_replays_through_real_runner(self):
        report = json.loads(subprocess.check_output([sys.executable, "ragnarok_coop.py", "demo"],
                                                    cwd=ROOT, text=True))
        written = json.loads((ROOT / "docs/ragnarok-coop-report.json").read_text(encoding="utf-8"))
        # Generated examples and decisions must match the archive. Hypothesis
        # may draw different property examples across dependency versions.
        for got, saved in zip(report["policies"], written["policies"], strict=True):
            self.assertEqual(got["short_witnesses"], saved["short_witnesses"])
            self.assertEqual(got["passed_candidates"], saved["passed_candidates"])
        self.assertTrue(report["verified"])
        self.assertEqual(report["total_wrong_policy_implementations"], 12)
        self.assertEqual(report["total_missed_by_examples_before"], 0)
        self.assertEqual(report["total_missed_by_targeted_examples"], 0)
        for row in report["policies"]:
            self.assertEqual(row["passed_candidates"], [row["policy"]])
            self.assertEqual(row["added_examples"], 0)


if __name__ == "__main__":
    unittest.main()

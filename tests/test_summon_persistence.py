"""Functional regressions for a passing artifact surviving optional refinement."""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import solomon
from goetia import marbas, seal, summon, zagan

ROOT = Path(__file__).resolve().parents[1]
PASS = """def split_offering(total, temples):
    q, r = divmod(total, temples)
    result = []
    for i in range(temples):
        result.append(q + (i < r))
    return result
"""
SHORT = """def split_offering(total, temples):
    q, r = divmod(total, temples)
    return [q + (i < r) for i in range(temples)]
"""
RUST = "pub fn split_offering(total: i64, temples: i64) -> i64 { total / temples }"


class SummonPersistenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.contract = self.root / "contract.py"
        shutil.copyfile(ROOT / "examples/offering/contract.py", self.contract)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(seal.seal(self.contract, True, "test"))
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()

    def _run(self):
        return next((self.root / "runs").iterdir())

    def _files(self, ext, code):
        run = self._run()
        self.assertEqual((run / f"final.{ext}").read_text(encoding="utf-8").strip(), code.strip())
        self.assertIn("Result: passed", (run / "report.md").read_text(encoding="utf-8"))
        data = json.loads((run / "log.json").read_text(encoding="utf-8"))
        self.assertTrue(data["attempts"][-1]["verdict"]["passed"])
        return data

    def test_cli_timeout_keeps_passing_artifact_before_shrink_and_provider(self):
        (self.scripts / "attempt_1.py").write_text(PASS)

        def checkpoint_before_shrink(_):
            self.assertIsNone(self._files("py", PASS)["refine"])
            return PASS

        class TimingOut(marbas.ScriptedMedium):
            def refine(inner, prompt, *, lang):
                self.assertIsNone(self._files("py", PASS)["refine"])
                raise TimeoutError("test timeout")

        args = ["solomon.py", "summon", str(self.contract), "--medium", "scripted", "--script",
                str(self.scripts), "--max-attempts", "1", "--trials", "8"]
        with contextlib.redirect_stdout(io.StringIO()), patch.object(sys, "argv", args), \
                patch.object(marbas, "make_medium", return_value=TimingOut(self.scripts)), \
                patch.object(zagan, "shrink", side_effect=checkpoint_before_shrink), \
                self.assertRaises(SystemExit) as result:
            solomon.main()
        self.assertEqual(result.exception.code, 0)
        self.assertEqual(self._files("py", PASS)["refine"]["error"], "TimeoutError")
        self.assertIn("kept the passing candidate", (self._run() / "report.md").read_text(encoding="utf-8"))

    def test_provider_failure_retains_accepted_and_checkpointed_shrink(self):
        (self.scripts / "attempt_1.py").write_text(PASS)

        class BrokenProvider(marbas.ScriptedMedium):
            def refine(inner, prompt, *, lang):
                self.assertTrue(self._files("py", SHORT)["shrink"]["accepted"])
                raise RuntimeError("test provider exit")

        with contextlib.redirect_stdout(io.StringIO()), patch.object(zagan, "shrink", return_value=SHORT):
            result = summon.summon(self.contract, BrokenProvider(self.scripts), max_attempts=1, trials=8)
        self.assertEqual(result.strip(), SHORT.strip())
        self.assertEqual(self._files("py", SHORT)["refine"]["error"], "RuntimeError")

    def test_smaller_but_wrong_refinement_cannot_replace_passing_candidate(self):
        (self.scripts / "attempt_1.py").write_text(PASS)
        (self.scripts / "refine.py").write_text("def split_offering(total, temples):\n    return []\n")
        with contextlib.redirect_stdout(io.StringIO()), patch.object(zagan, "shrink", return_value=PASS):
            summon.summon(self.contract, marbas.ScriptedMedium(self.scripts), max_attempts=1, trials=8)
        refinement = self._files("py", PASS)["refine"]
        self.assertFalse(refinement["accepted"])
        self.assertFalse(refinement["verdict"]["passed"])

    def test_rust_checkpoint_copies_verified_wasm_before_provider(self):
        (self.scripts / "attempt_1.rs").write_text(RUST)

        def simulated_rust_result(_, __, code, path, ___):
            path.write_text(code)
            path.with_suffix(".wasm").write_bytes(b"verified simulated artifact")
            return [], [], None, {"passed": True, "reasons": []}

        class TimingOut(marbas.ScriptedMedium):
            def refine(inner, prompt, *, lang):
                self.assertIsNone(self._files("rs", RUST)["refine"])
                self.assertEqual((self._run() / "final.wasm").read_bytes(), b"verified simulated artifact")
                raise TimeoutError("test timeout")

        with contextlib.redirect_stdout(io.StringIO()), patch.object(summon.malphas, "available", return_value=True), \
                patch.object(summon, "_examine_rust", side_effect=simulated_rust_result):
            result = summon.summon(self.contract, TimingOut(self.scripts), max_attempts=1, trials=8, lang="rust")
        self.assertEqual(result.strip(), RUST)
        self.assertEqual(self._files("rs", RUST)["refine"]["error"], "TimeoutError")
        self.assertEqual((self._run() / "final.wasm").read_bytes(), b"verified simulated artifact")



class PublicMissFeedbackTests(unittest.TestCase):
    """Improve mode tells the provider which public cases it missed, and nothing about held-out ones."""

    def misses(self, details):
        return summon._public_misses(None, {"benchmark": {"details": details}})

    def test_sealed_description_of_a_missed_public_case_is_relayed(self):
        shapes = {
            "group": lambda group, done, about: {"group": group, "found": done, **about},
            "wrong": lambda group, done, about: {"kind": "wrong" if group == "gate" else "heldout", "caught": done, **about},
            "shrink": lambda group, done, about: {"kind": "shrink" if group == "gate" else "heldout", "smaller": done, **about},
        }
        for name, case in shapes.items():
            with self.subTest(shape=name):
                text = "\n".join(self.misses({
                    "plain-miss": case("gate", False, {}),
                    "told-miss": case("gate", False, {"about": "ranges may touch"}),
                    "told-hit": case("gate", True, {"about": "already solved"}),
                    "secret-miss": case("heldout", False, {"about": "must stay hidden"}),
                }))
                self.assertIn("plain-miss", text)
                self.assertIn("told-miss（ranges may touch）", text)
                for hidden in ("told-hit", "already solved", "secret-miss", "must stay hidden"):
                    self.assertNotIn(hidden, text)

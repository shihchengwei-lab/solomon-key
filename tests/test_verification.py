import ast
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from goetia import contract, mcp_tools, verification

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "deep_trial"
PROBE = {"init": {}, "ops": [(name, {}) for name in ("add", "tag", "move", "reserve", "donate")]}


def cli(folder, *args):
    return subprocess.run([sys.executable, str(ROOT / "solomon.py"), *args], cwd=folder,
                          capture_output=True, text=True, encoding="utf-8", timeout=60)


class SharedVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root = Path(t.name)
        p = cls.root / "contract.py"
        p.write_bytes((EXAMPLE / p.name).read_bytes())
        s = cli(cls.root, "seal", p.name, "--yes")
        assert s.returncode == 0, (s.stdout, s.stderr)
        cls.contract_bytes, cls.seal_bytes = p.read_bytes(), p.with_suffix(".seal.json").read_bytes()
        cls.good_code = (EXAMPLE / "answer_1.py").read_text(encoding="utf-8")
        cls.early_code = cls.good_code.replace('state["donated"] >= 4', 'state["donated"] >= 0')
        cls.late_code = cls.good_code.replace('state["donated"] >= 4', 'state["donated"] >= 5')

    def case(self, code, replay_inputs=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        d = Path(temp.name)
        c = d / "contract.py"
        c.write_bytes(self.contract_bytes)
        c.with_suffix(".seal.json").write_bytes(self.seal_bytes)
        (d / "attempt_1.py").write_text(code, encoding="utf-8")
        if replay_inputs is not None:
            (d / "counterexamples.json").write_text(json.dumps({"inputs": replay_inputs}), encoding="utf-8")
        return d, c

    def test_three_entrypoints_agree_on_baseline_failure_and_first_counterexample(self):
        old = [repr(PROBE)]
        summon_dir, _ = self.case(self.early_code, old)
        mcp_dir, _ = self.case(self.early_code, old)
        deep_dir, _ = self.case(self.early_code, old)
        cmd = cli(summon_dir, "summon", "contract.py", "--medium", "scripted", "--script", ".",
                  "--max-attempts", "1", "--trials", "12")
        self.assertEqual(cmd.returncode, 1, cmd.stderr)
        packet = json.loads(next((summon_dir / "runs").glob("*/log.json")).read_text(encoding="utf-8-sig"))
        tried = packet["attempts"][0]
        with patch.object(verification, "evaluate", wraps=verification.evaluate) as base:
            mcp_ok, mcp_text = mcp_tools.judge(mcp_dir, "contract.py", self.early_code, 12)
        base.assert_called_once()
        cmd = cli(deep_dir, "deep-trial", "contract.py", "attempt_1.py", "--trials", "12", "--json")
        self.assertEqual(cmd.returncode, 1, cmd.stderr)
        opts = json.loads(cmd.stdout)
        self.assertFalse(tried["verdict"]["passed"])
        self.assertFalse(mcp_ok)
        self.assertFalse(opts["verdict"]["passed"])
        self.assertEqual(opts["trial"]["deep"]["status"], "skipped-baseline")
        first = next(r for r in tried["trial"]["rules"] if not r["ok"])
        deep_first = next(r for r in opts["trial"]["rules"] if not r["ok"])
        self.assertEqual(first, deep_first)
        self.assertIn(first["counterexample"]["shown"], mcp_text)
        self.assertEqual(json.loads((deep_dir / "counterexamples.json").read_text(encoding="utf-8")), {"inputs": old})

    def test_same_candidate_only_fails_after_opt_in(self):
        ordinary, _ = self.case(self.late_code)
        advanced, _ = self.case(self.late_code)
        mcp_ok, _ = mcp_tools.judge(ordinary, "contract.py", self.late_code, 12)
        options = ("deep-trial", "contract.py", "attempt_1.py", "--trials", "12", "--json")
        got = cli(advanced, *options)
        report = json.loads(got.stdout)
        self.assertTrue(mcp_ok)
        self.assertTrue(report["baseline_passed"])
        self.assertEqual(got.returncode, 1)
        self.assertEqual(report["trial"]["deep"]["extra_ops"], 25)
        self.assertFalse((advanced / "counterexamples.json").exists())

    def test_core_only_returns_evidence_while_existing_adapters_choose_to_store(self):
        d, cp = self.case(self.early_code)
        replay = d / "counterexamples.json"
        model = contract.load(cp)
        listing = sorted(p.name for p in d.iterdir())
        result = verification.evaluate(cp, model, self.early_code, 12, replay_file=replay)
        self.assertFalse(result.verdict["passed"])
        self.assertEqual(sorted(p.name for p in d.iterdir()), listing)
        self.assertFalse(replay.exists())
        first = next(r["counterexample"]["input"] for r in result.trial["rules"] if not r["ok"])
        ok, _text = mcp_tools.judge(d, "contract.py", self.early_code, 12)
        self.assertFalse(ok)
        stored = json.loads(replay.read_text(encoding="utf-8"))
        self.assertEqual(ast.literal_eval(stored["inputs"][0]), first)

    def test_rust_artifact_is_returned_not_written_into_user_project(self):
        d, cp = self.case(self.good_code)
        code = "pub fn f(x: i64) -> i64 { x }"
        def stub_build(source, path):
            self.assertEqual(code, source)
            path.write_bytes(b"wasm-fixture")
            return {"ok": True, "wasm": path}
        def stub_trial(snapshot, candidate, n, **options):
            self.assertEqual(snapshot.read_bytes(), cp.read_bytes())
            self.assertEqual(candidate.read_bytes(), b"wasm-fixture")
            return {"loaded": True, "examples": [], "rules": []}
        with patch.object(verification.andromalius, "scan_rust", return_value=[]), \
             patch.object(verification.andromalius, "check_build", return_value=[]), \
             patch.object(verification.malphas, "build", side_effect=stub_build), \
             patch.object(verification.vassago, "trial", side_effect=stub_trial):
            result = verification.evaluate(cp, contract.load(cp), code, 5, lang="rust")
        self.assertTrue(result.verdict["passed"])
        self.assertEqual(result.wasm, b"wasm-fixture")
        self.assertEqual(list(d.glob("*.wasm")), [])


if __name__ == "__main__":
    unittest.main()

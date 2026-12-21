"""claude-cli 模式的管線測試：用一個假的 claude 執行檔，不需要登入或網路。

真的 Claude Code 會不會寫出好答案不在這裡測；這裡測的是工具怎麼叫它、怎麼讀它、
出錯時會不會停下來而不是把錯誤訊息當成答案。
"""

import contextlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

from goetia import marbas, seal, summon

ROOT = Path(__file__).resolve().parents[1]

FAKE = textwrap.dedent('''\
    #!{python}
    import json, os, sys
    prompt = sys.stdin.read()
    log = os.environ["FAKE_CLAUDE_LOG"]
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps({{"argv": sys.argv[1:], "cwd_files": os.listdir("."),
                            "prompt_len": len(prompt), "refine": "你是扎岡" in prompt}}) + "\\n")
    mode = os.environ.get("FAKE_CLAUDE_MODE", "ok")
    if mode == "auth":
        print(json.dumps({{"type": "result", "is_error": True, "result": "Not logged in"}}))
        sys.exit(0)
    if mode == "garbage":
        print("this is not json")
        sys.exit(1)
    code = ("def split_offering(total, temples):\\n"
            "    q, r = divmod(total, temples)\\n"
            "    return [q + (i < r) for i in range(temples)]\\n")
    print(json.dumps({{"type": "result", "is_error": False, "result": "```python\\n" + code + "```"}}))
''')


class ClaudeCLITests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.exe = self.root / "fake-claude"
        self.exe.write_text(FAKE.format(python=sys.executable), encoding="utf-8")
        self.exe.chmod(self.exe.stat().st_mode | stat.S_IXUSR)
        self.log = self.root / "calls.jsonl"
        env = {"SOLOMON_CLAUDE": str(self.exe), "FAKE_CLAUDE_LOG": str(self.log)}
        p = patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        self.contract = self.root / "contract.py"
        shutil.copyfile(ROOT / "examples/offering/contract.py", self.contract)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(seal.seal(self.contract, True, "test"))

    def _calls(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    @unittest.skipIf(os.name == "nt", "假的 claude 是 shebang 腳本")
    def test_full_round_through_claude_cli(self):
        medium = marbas.make_medium("claude-cli", model="some-model")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(summon.summon(self.contract, medium, max_attempts=2, trials=20))
        calls = self._calls()
        self.assertGreaterEqual(len(calls), 2)          # 一次寫實作、一次精煉
        self.assertTrue(calls[-1]["refine"])
        for c in calls:
            self.assertEqual(c["cwd_files"], [])        # 在空資料夾裡跑，看不到契約
            self.assertIn("--tools", c["argv"])
            self.assertEqual(c["argv"][c["argv"].index("--tools") + 1], "")
            self.assertIn("--model", c["argv"])
            self.assertGreater(c["prompt_len"], 0)      # 題目從標準輸入送進去
            self.assertFalse(any("split_offering" in a for a in c["argv"]))
        run = next((self.root / "runs").iterdir())
        self.assertIn("Result: passed", (run / "report.md").read_text(encoding="utf-8"))

    @unittest.skipIf(os.name == "nt", "假的 claude 是 shebang 腳本")
    def test_login_error_stops_instead_of_becoming_an_answer(self):
        with patch.dict(os.environ, {"FAKE_CLAUDE_MODE": "auth"}):
            with self.assertRaisesRegex(RuntimeError, "Not logged in"):
                marbas.ClaudeCLIMedium().write("題目")
            proc = subprocess.run([sys.executable, str(ROOT / "solomon.py"), "summon", str(self.contract),
                                   "--medium", "claude-cli", "--max-attempts", "1", "--trials", "5"],
                                  capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Not logged in", proc.stderr)

    @unittest.skipIf(os.name == "nt", "假的 claude 是 shebang 腳本")
    def test_unreadable_output_is_an_error(self):
        with patch.dict(os.environ, {"FAKE_CLAUDE_MODE": "garbage"}):
            with self.assertRaisesRegex(RuntimeError, "returned no readable response"):
                marbas.ClaudeCLIMedium().write("題目")

    def test_answer_survives_a_working_folder_that_cannot_be_removed(self):
        # On Windows a process left behind by claude can keep the empty folder in use.
        real_rmdir, kept = os.rmdir, []

        def locked(path, *args, **kwargs):
            if "solomon-craftsman-" in str(path):
                kept.append(path)
                raise PermissionError(32, "in use", str(path))
            return real_rmdir(path, *args, **kwargs)

        reply = subprocess.CompletedProcess([], 0, json.dumps({"is_error": False, "result": "answer"}), "")
        with patch.object(marbas.shutil, "which", return_value="claude"), \
                patch.object(marbas.subprocess, "run", return_value=reply), patch.object(os, "rmdir", locked):
            self.assertEqual(marbas.ClaudeCLIMedium().write("prompt"), "answer")
        self.assertTrue(kept)
        for path in kept:
            shutil.rmtree(path, ignore_errors=True)

    def test_missing_claude_says_how_to_fix(self):
        with self.assertRaisesRegex(RuntimeError, "Install Claude Code"):
            marbas.ClaudeCLIMedium(exe=str(self.root / "no-such-claude")).write("題目")


if __name__ == "__main__":
    unittest.main()

"""MCP 服務：判題和挑漏洞。工具本身用 goetia.mcp_tools 測；另外真的起一個 MCP 服務走一趟 stdio。"""

import asyncio
import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from goetia import contract, mcp_tools, seal, vassago

ROOT = Path(__file__).resolve().parents[1]
PASS = """def split_offering(total, temples):
    q, r = divmod(total, temples)
    return [q + (i < r) for i in range(temples)]
"""
WRONG = """def split_offering(total, temples):
    return [total // temples] * temples
"""

try:
    import mcp  # noqa: F401
    HAVE_MCP = True
except ImportError:
    HAVE_MCP = False


class _Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "c").mkdir()
        self.contract = self.root / "c" / "contract.py"
        shutil.copyfile(ROOT / "examples/offering/contract.py", self.contract)
        shutil.copyfile(ROOT / "examples/offering/contract_draft.py", self.root / "c" / "draft.py")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(seal.seal(self.contract, True, "test"))


class McpToolTests(_Fixture):
    def test_describe_shows_rules_and_seal_state(self):
        text = mcp_tools.describe(self.root, "c/contract.py")
        self.assertIn("Contract seal: Sealed", text)
        self.assertIn("split_offering", text)
        self.assertIn("R1", text)

    def test_judge_passes_right_code_and_explains_wrong_code(self):
        ok, text = mcp_tools.judge(self.root, "c/contract.py", PASS, trials=50)
        self.assertTrue(ok, text)
        ok, text = mcp_tools.judge(self.root, "c/contract.py", WRONG, trials=50)
        self.assertFalse(ok)
        self.assertIn("Candidate rejected", text)

    def test_judge_blocks_cheating_code(self):
        ok, text = mcp_tools.judge(self.root, "c/contract.py", "import os\n" + PASS, trials=10)
        self.assertFalse(ok)
        self.assertIn("os", text)

    def test_judge_refuses_unsealed_or_edited_contracts(self):
        with self.assertRaisesRegex(mcp_tools.ToolError, "Contract is not sealed"):
            mcp_tools.judge(self.root, "c/draft.py", PASS)
        contract.make_writable(self.contract)
        with open(self.contract, "a", encoding="utf-8") as f:
            f.write("\n# 改一下\n")
        with self.assertRaisesRegex(mcp_tools.ToolError, "Contract changed after sealing"):
            mcp_tools.judge(self.root, "c/contract.py", PASS)

    def test_only_contracts_inside_the_root(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        other = Path(outside.name) / "contract.py"
        shutil.copyfile(self.contract, other)
        for path in (str(other), "../" + Path(outside.name).name + "/contract.py"):
            with self.assertRaisesRegex(mcp_tools.ToolError, "must be inside the project directory"):
                mcp_tools.describe(self.root, path)

    def test_benchmark_contracts_are_not_exposed(self):
        bench = self.root / "c" / "bench_contract.py"
        bench.write_text(self.contract.read_text(encoding="utf-8")
                         + "\n\ndef BENCHMARK(impl):\n    return {'passed': True}\n", encoding="utf-8")
        for call in (lambda: mcp_tools.describe(self.root, "c/bench_contract.py"),
                     lambda: mcp_tools.audit(self.root, "c/bench_contract.py"),
                     lambda: mcp_tools.judge(self.root, "c/bench_contract.py", PASS)):
            with self.assertRaisesRegex(mcp_tools.ToolError, "Contracts with benchmarks"):
                call()

    def test_audit_finds_the_missing_rule_in_a_draft(self):
        ok, text = mcp_tools.audit(self.root, "c/draft.py")
        self.assertFalse(ok)
        self.assertIn("Possible gap", text)
        ok, text = mcp_tools.audit(self.root, "c/contract.py")
        self.assertTrue(ok, text)


@unittest.skipUnless(HAVE_MCP, "沒有安裝 mcp 套件")
class McpServerTests(_Fixture):
    def _call(self):
        from mcp.client.session import ClientSession
        from mcp.client.stdio import StdioServerParameters, stdio_client

        async def go():
            params = StdioServerParameters(command=sys.executable,
                                           args=[str(ROOT / "solomon_mcp.py"), "--root", str(self.root)])
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = (await session.list_tools()).tools
                    names = sorted(t.name for t in tools)
                    shape = next(t for t in tools if t.name == "judge").model_dump()
                    shape = shape.get("input_schema") or shape.get("inputSchema")   # 欄位名隨 mcp 套件版本不同
                    self.offered_trials = shape["properties"]["trials"]["default"]
                    good = await session.call_tool("judge", {"contract_path": "c/contract.py", "code": PASS,
                                                             "trials": 30})
                    bad = await session.call_tool("judge", {"contract_path": "c/draft.py", "code": PASS})
                    gaps = await session.call_tool("audit", {"contract_path": "c/draft.py"})
                    return names, good.content[0].text, bad.content[0].text, gaps.content[0].text
        return asyncio.run(go())

    def test_server_over_stdio(self):
        names, good, bad, gaps = self._call()
        self.assertEqual(names, ["audit", "describe", "judge"])   # 沒有封印、解封、題庫評分
        self.assertIn("Passed.", good)
        self.assertIn("Contract is not sealed", bad)
        self.assertIn("Possible gap", gaps)
        self.assertEqual(self.offered_trials, vassago.DEFAULT_TRIALS)   # AI 工具看到的預設，和命令列是同一個


if __name__ == "__main__":
    unittest.main()

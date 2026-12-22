"""所羅門的小鑰匙：MCP 服務（判題和挑漏洞）。

讓 Claude Code 這類 AI 工具在寫程式時，隨時拿封印好的契約驗自己的程式。
只開放 describe、judge、audit 三個工具；封印、解封和題庫評分不開放。

    python3 solomon_mcp.py --root <專案資料夾>

加進 Claude Code：
    claude mcp add solomon -- python3 /完整路徑/solomon_mcp.py --root /你的專案資料夾
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from goetia import mcp_tools, vassago  # noqa: E402


def build_server(root):
    from mcp.server.mcpserver import MCPServer
    server = MCPServer(
        name="solomon",
        instructions=(
            "Check Python candidates against human-reviewed acceptance contracts. Use describe to read the rules and examples. "
            "Use judge to test a candidate and get counterexamples. Use audit to check a draft for gaps. "
            "Only a person can seal the contract. Sealing is not available through this server."),
    )

    def _run(fn, *args):
        try:
            return fn(root, *args)
        except mcp_tools.ToolError as e:
            return False, f"Could not run the check: {e}"

    # 寫成 async：工具直接在主執行緒跑。
    @server.tool()
    async def describe(contract_path: str) -> str:
        """Read the contract's signature, purpose, rules, examples, and seal status. Use a path relative to the project directory."""
        try:
            return mcp_tools.describe(root, contract_path)
        except mcp_tools.ToolError as e:
            return f"Could not run the check: {e}"

    @server.tool()
    async def judge(contract_path: str, code: str, trials: int = vassago.DEFAULT_TRIALS) -> str:
        """Test Python candidate source against a sealed contract. The source must define the required functions.
        Runs static checks, examples, and property tests without an AI call. Returns counterexamples when a rule fails."""
        return _run(mcp_tools.judge, contract_path, code, trials)[1]

    @server.tool()
    async def audit(contract_path: str) -> str:
        """Check a contract for inconsistent examples and rules that allow other outputs. Draft contracts are accepted."""
        return _run(mcp_tools.audit, contract_path)[1]

    return server


def main():
    ap = argparse.ArgumentParser(description="Solomon's Key MCP server")
    ap.add_argument("--root", default=".", help="Project directory containing the allowed contracts")
    args = ap.parse_args()
    build_server(Path(args.root).resolve()).run("stdio")


if __name__ == "__main__":
    main()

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

from goetia import mcp_tools  # noqa: E402


def build_server(root):
    from mcp.server.mcpserver import MCPServer
    server = MCPServer(
        name="solomon",
        instructions=(
            "所羅門的小鑰匙：用人封印好的驗收契約檢查 Python 函式。先用 describe 看契約的規則和範例，"
            "寫好實作後用 judge 判；沒過就照回報的反例修改再判。audit 替契約草稿找漏洞。"
            "契約只有人能封印，這裡沒有封印工具。"),
    )

    def _run(fn, *args):
        try:
            return fn(root, *args)
        except mcp_tools.ToolError as e:
            return False, f"無法執行：{e}"

    # 寫成 async：工具直接在主執行緒跑，凱姆的計時訊號才能用。
    @server.tool()
    async def describe(contract_path: str) -> str:
        """讀一份契約的公開內容：函式簽名、用途、規則、範例和封印狀態。contract_path 是專案資料夾裡的相對路徑。"""
        try:
            return mcp_tools.describe(root, contract_path)
        except mcp_tools.ToolError as e:
            return f"無法執行：{e}"

    @server.tool()
    async def judge(contract_path: str, code: str, trials: int = 200) -> str:
        """用封印好的契約判一段 Python 實作（整個模組的原始碼，要定義契約裡的函式）。
        不用 AI：先做作弊檢查，再跑範例和每條規則的隨機測試，不通過時附上反例。"""
        return _run(mcp_tools.judge, contract_path, code, trials)[1]

    @server.tool()
    async def audit(contract_path: str) -> str:
        """凱姆替契約挑漏洞：找出範例和規則的矛盾，以及規則太鬆、別的答案也能通過的地方。契約草稿也可以用。"""
        return _run(mcp_tools.audit, contract_path)[1]

    return server


def main():
    ap = argparse.ArgumentParser(description="所羅門的小鑰匙 MCP 服務")
    ap.add_argument("--root", default=".", help="契約所在的專案資料夾；只認這個資料夾裡的契約")
    args = ap.parse_args()
    build_server(Path(args.root).resolve()).run("stdio")


if __name__ == "__main__":
    main()

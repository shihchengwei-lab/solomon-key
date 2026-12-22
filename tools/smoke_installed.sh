#!/usr/bin/env bash
# 在專案資料夾以外，用「已經 pip 安裝好」的 solomon 跑一輪：版本、挑漏洞、封印、召喚、判題、MCP 工具清單。
# 用法：bash tools/smoke_installed.sh   （solomon 和 solomon-mcp 要在 PATH 上）
set -euo pipefail
src="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cd "$work"
mkdir c s
cp "$src/examples/offering/contract.py" c/contract.py
printf 'def split_offering(total, temples):\n    q, r = divmod(total, temples)\n    return [q + (i < r) for i in range(temples)]\n' > s/attempt_1.py

solomon --version
solomon audit c/contract.py
solomon seal c/contract.py --yes
solomon summon c/contract.py --medium scripted --script s --max-attempts 1 --trials 50 | tee summon.txt
grep -q "Result: passed" c/runs/*/report.md
# 出題器在安裝版也要真的出題：它只靠契約自己的輸入定義，不依賴專案資料夾裡的檔案
grep -q "Boundary inputs from the generator: [1-9]" summon.txt

python "$src/examples/deep_trial/ci_demo.py" "$work/judge-demo"

python - <<'PY'
import asyncio, shutil
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

async def main():
    params = StdioServerParameters(command=shutil.which("solomon-mcp"), args=["--root", "."])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            names = sorted(t.name for t in (await s.list_tools()).tools)
            assert names == ["audit", "describe", "judge"], names
            out = await s.call_tool("describe", {"contract_path": "c/contract.py"})
            assert "Contract seal: Sealed" in out.content[0].text
            print("MCP 工具：", names)

asyncio.run(main())
PY
echo "安裝後的冒煙測試通過"

#!/usr/bin/env bash
# 準備 Rust 模式（--lang rust）要的東西：Rust 編譯器、wasm32 目標、Python 的 wasmtime。
# 用法：bash tools/setup_rust.sh
# 只用官方的 rustup 和 pip；不會改你專案以外的設定，除了替 rustup 預設工具鏈加一個編譯目標。
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v rustup >/dev/null 2>&1; then
  echo "找不到 rustup。請先照官方說明安裝 Rust：https://rustup.rs"
  echo "（Linux、macOS、WSL 通常是一行指令；裝好後重開終端機，再跑一次這個腳本）"
  exit 1
fi

if ! rustup default >/dev/null 2>&1; then
  echo "rustup 還沒有預設工具鏈，先裝 stable……"
  rustup default stable
fi

echo "加上 WebAssembly 編譯目標 wasm32-unknown-unknown……"
rustup target add wasm32-unknown-unknown

PY="${PYTHON:-python3}"
echo "安裝 Python 的 wasmtime（版本照 requirements.txt）……"
"$PY" -m pip install "$(grep -E '^wasmtime==' requirements.txt | cut -d' ' -f1)"

if "$PY" -c "import sys; from goetia import malphas; sys.exit(0 if malphas.available() else 1)"; then
  echo "好了：Rust 模式可以用。試試 python3 solomon.py summon <契約.py> --lang rust ..."
else
  echo "還差一點：rustc、wasm32 目標或 wasmtime 有一樣沒找到。請把上面的訊息貼給維護者。"
  exit 1
fi

#!/usr/bin/env bash
# 從頭到尾跑一次示範：挑草稿毛病 → 封印正式契約 → 召喚（劇本模式）
set -e
cd "$(dirname "$0")"
C=examples/offering/contract.py
echo "=== 1. 凱姆檢查草稿契約 ==="
python3 solomon.py audit examples/offering/contract_draft.py || true
echo; echo "=== 2. 所羅門王封印正式契約 ==="
python3 solomon.py unseal "$C" >/dev/null
python3 solomon.py seal "$C" --yes
echo; echo "=== 3. 召喚 ==="
python3 solomon.py summon "$C" --medium scripted --script examples/offering/scripted --max-attempts 6

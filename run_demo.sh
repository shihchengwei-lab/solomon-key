#!/usr/bin/env bash
# 從頭到尾跑一次示範：挑草稿毛病 → 封印正式契約 → 召喚（劇本模式）
# 示範用的是契約的複本，放在暫存資料夾裡，不會動到 examples/ 裡已封印的契約和它的紀錄。
set -e
cd "$(dirname "$0")"
DEMO=$(mktemp -d)
cp examples/offering/contract.py "$DEMO/contract.py"
C="$DEMO/contract.py"
echo "=== 1. 凱姆檢查草稿契約 ==="
python3 solomon.py audit examples/offering/contract_draft.py || true
echo; echo "=== 2. 所羅門王封印正式契約（複本）==="
python3 solomon.py seal "$C" --yes
echo; echo "=== 3. 召喚 ==="
python3 solomon.py summon "$C" --medium scripted --script examples/offering/scripted --max-attempts 6
echo; echo "示範的契約複本、封印和報告都在 $DEMO"

"""拿任何一個檔案去跑一份契約的試煉，不用 AI。用來重算舊版魔神在新題庫上的分數。

用法：python3 tools/score_file.py <契約.py> <候選檔.py>
例如：python3 tools/score_file.py examples/caim5/contract.py goetia/hunters/archive/caim_v3.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from goetia import contract, vassago  # noqa: E402


def main(contract_path, candidate_path, trials=200):
    # 等多久由契約決定：帶大題庫的契約會宣告自己的 TRIAL_TIMEOUT，和判題時用的是同一個值
    timeout = getattr(contract.load(contract_path), "TRIAL_TIMEOUT", 120)
    r = vassago.trial(contract_path, candidate_path, trials, timeout=timeout)
    if not r.get("loaded", False):
        print("載入失敗：", r.get("load_error"))
        return 1
    for x in r.get("rules", []):
        print(("✓" if x["ok"] else "✗"), x["id"])
    b = r.get("benchmark")
    if b is not None:
        print(json.dumps(b, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 200))

"""新瓦沙克用的輸入格式登記表：依函式名稱查格式與有效性條件。

內容和瓦沙克契約（examples/vassago/contract.py）題庫裡的格式相同。
契約本身若有 INPUT_SCHEMA / INPUT_VALID，以契約為準。
"""
import importlib.util
from pathlib import Path

_V = Path(__file__).resolve().parents[2] / "examples" / "vassago" / "contract.py"


def lookup(func_name):
    spec = importlib.util.spec_from_file_location("vassago_contract", _V)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for p in m.PROBLEMS.values():
        if p["func"] == func_name:
            return p["schema"], p["valid"]
    return None, None

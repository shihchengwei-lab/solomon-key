"""已退役：輸入格式改由 goetia/input_schema.py 從契約自己的 INPUTS 讀出，不再依函式名稱查表。
此檔原本放在 goetia/hunters/，下面 _V 的路徑以原位置為準，搬到這裡後不再能執行。

以下是退役前的說明。新瓦沙克用的輸入格式登記表：依函式名稱查格式與有效性條件。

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

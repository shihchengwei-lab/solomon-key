"""出題迴圈的判官：一份錯誤版本是不是真的錯、現行裁判抓不抓得到。

用法：python3 oracle.py <錯誤版本.py> <證據.json> [--planner <出題器.py>]
證據是一串操作：{"init": {"thresholds": [...], "deities": [...]}, "ops": [["walk", {"steps": 5}], ...]}
"""
import copy, importlib.util, json, sys
from pathlib import Path
REPO = Path("/tmp/skrepo")
sys.path.insert(0, str(REPO))
from goetia import andromalius, conjuration, contract, machine  # noqa

CONTRACT = REPO / "examples/devotion/contract.py"
REFERENCE = Path("/tmp/dv/good.py")
SEEDS = (0, 1, 2)
NAMES = {"甲", "乙", "丙", "丁"}


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def in_domain(w):
    """證據要落在裁判隨機測試的範圍裡。"""
    try:
        t, d, ops = w["init"]["thresholds"], w["init"]["deities"], w["ops"]
    except Exception:
        return "證據格式不對"
    if not (len(t) == 4 and all(type(x) is int and 1 <= x <= 600000 for x in t) and t == sorted(set(t))):
        return "門檻要是 4 個由小到大、不重複、1 到 600000 的整數"
    if not (1 <= len(d) <= 4 and len(set(d)) == len(d) and set(d) <= NAMES):
        return "神明名單要是 1 到 4 位、不重複、從 甲乙丙丁 裡挑"
    if len(ops) > 20:
        return "最多 20 步"
    for op, a in ops:
        if op == "walk" and not (set(a) == {"steps"} and type(a["steps"]) is int and -1000 <= a["steps"] <= 150000):
            return "walk 的步數要在 -1000 到 150000"
        elif op == "switch" and not (set(a) == {"deity"} and a["deity"] in NAMES | {"戊"}):
            return "switch 的神明要是 甲乙丙丁戊 之一"
        elif op == "new_day" and a != {}:
            return "new_day 不帶參數"
        elif op not in ("walk", "switch", "new_day"):
            return f"沒有 {op} 這個操作"
    return None


def funcs_of(path, name):
    m = load(path, name)
    mod = contract.load(CONTRACT)
    return {n: getattr(m, n) for n in machine.function_names(mod)}


def plans(planner, mod, seed, n=200):
    if not planner:
        return []
    pool = machine.sample_pool(mod)
    names = {k: f"c{i}" for i, k in enumerate(pool["commands"], 1)}
    back = {v: k for k, v in names.items()}
    anon = {"init": pool["init"], "commands": {names[k]: v for k, v in pool["commands"].items()},
            "max_steps": pool["max_steps"]}
    out = []
    for s in load(planner, "planner").plan_sequences(copy.deepcopy(anon), n, seed):
        real = {"init": s["init"], "ops": [[back[o], a] for o, a in s["ops"]]}
        if machine.valid_plan(pool, real):
            out.append(machine.as_input(real))
    return out


def verdict(bug, witness_path, planner):
    mod = contract.load(CONTRACT)
    code = Path(bug).read_text(encoding="utf-8")
    cheat = andromalius.scan_machine(code, machine.function_names(mod))
    if cheat:
        return {"valid": False, "why": "作弊檢查擋下：" + "；".join(cheat[:2])}
    w = json.loads(Path(witness_path).read_text(encoding="utf-8"))
    why = in_domain(w)
    if why:
        return {"valid": False, "why": why}
    inp = {"init": w["init"], "ops": [(o, a) for o, a in w["ops"]]}
    ref = machine.Reduced(mod, conjuration._type_check, funcs_of(REFERENCE, "ref")).call
    try:
        want = ref(**copy.deepcopy(inp))
    except Exception as e:
        return {"valid": False, "why": f"正確版本照證據跑出錯：{e}"}
    try:
        got = machine.Reduced(mod, conjuration._type_check, funcs_of(bug, "bug")).call(**copy.deepcopy(inp))
    except Exception as e:
        got = f"出錯 {type(e).__name__}"
    if got == want:
        return {"valid": False, "why": "照證據做，錯誤版本和正確版本結果一樣，證明不了是錯"}
    caught = []
    for s in SEEDS:
        hit, how = machine.quick_judge(mod, funcs_of(bug, f"bug{s}"), 200, plans(planner, mod, s),
                                       conjuration._type_check, seed=s)
        caught.append(how if hit else None)
    return {"valid": True, "caught_by_seed": caught,
            "judge": "全抓" if all(caught) else ("全漏" if not any(caught) else "有時抓到")}


if __name__ == "__main__":
    planner = sys.argv[sys.argv.index("--planner") + 1] if "--planner" in sys.argv else None
    print(json.dumps(verdict(sys.argv[1], sys.argv[2], planner), ensure_ascii=False))

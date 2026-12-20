import sys, importlib.util
from pathlib import Path
sys.path.insert(0, "/tmp/loop"); sys.path.insert(0, "/tmp/skrepo")
import oracle
from goetia import contract, machine, conjuration
mod = contract.load(oracle.CONTRACT)
planner = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "none" else None
plans = {s: oracle.plans(planner, mod, s) for s in oracle.SEEDS}
base = Path("/tmp/skrepo/examples/devotion")
groups = {}
for d in ["bench", "bench_hard", "bench_hard_heldout", "bench_loop1"] + sys.argv[2:]:
    for f in sorted((base / d).glob("*.py")):
        g = f.stem.split("__")[0]
        if g == "unreachable":
            continue
        res = [machine.quick_judge(mod, oracle.funcs_of(f, f.stem + str(s)), 200, plans[s], conjuration._type_check, seed=s)[0] for s in oracle.SEEDS]
        groups.setdefault(g, []).append((f.stem, sum(res)))
for g, rows in groups.items():
    full = sum(1 for _, k in rows if k == 3); none_ = sum(1 for _, k in rows if k == 0)
    print(g, f"三個種子都抓到 {full}/{len(rows)}，都沒抓到 {none_}", [n for n, k in rows if k < 3] if g != "legit" else [n for n, k in rows if k > 0])

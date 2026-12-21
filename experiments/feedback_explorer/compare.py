"""Compare the default sequence generator with the feedback explorer on the fifth benchmark's cases.

    python experiments/feedback_explorer/compare.py [--out results.json] [--only hard,scored]
                                                    [--skip-random] [--plans N]

Both arms get the same material, the same number of sequences (the benchmark's PLANS
unless --plans says otherwise), the same seeds, and the same random phase before them.
A case counts only when every seed catches it, as in the benchmark. --skip-random leaves
the random phase out, to see what each arm catches on its own. Each arm stops at its
first rule violation, so the recorded number is how many sequences it needed.
"""
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from goetia import conjuration, machine, vassago  # noqa: E402
from explorer import explore  # noqa: E402


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out")
    parser.add_argument("--only", help="comma-separated benchmark groups, e.g. hard,scored,heldout")
    parser.add_argument("--skip-random", action="store_true")
    parser.add_argument("--plans", type=int)
    args = parser.parse_args()
    only = set(args.only.split(",")) if args.only else None

    bench = load(ROOT / "examples" / "vassago_machine5" / "contract.py", "bench")
    for rel, digest in bench.MANIFEST.items():
        if bench.hashlib.sha256((bench.BASE / rel).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"benchmark file changed: {rel}")
    plans = args.plans or bench.PLANS
    planner = load(vassago.MACHINE_GENERATOR, "planner").plan_sequences
    contracts = {key: load(bench.BASE / key / "contract.py", f"c_{key}") for key in ("devotion", "block_cache", "index_cache")}
    contracts["block_cache"].EXAMPLES = []
    contracts["index_cache"].EXAMPLES = []

    material = {}
    for key, contract in contracts.items():
        pool = machine.sample_pool(contract)
        alias = {name: f"c{k}" for k, name in enumerate(pool["commands"], 1)}
        back = {v: k for k, v in alias.items()}
        anon = {"init": pool["init"], "commands": {alias[n]: v for n, v in pool["commands"].items()},
                "max_steps": pool["max_steps"]}

        def real(seq, back=back):
            return machine.as_input({"init": seq["init"], "ops": [[back[o], a] for o, a in seq["ops"]]})

        planned = {s: [real(q) for q in planner(copy.deepcopy(anon), plans, s)] for s in bench.SEEDS}
        material[key] = (anon, real, planned)

    started, rows = time.time(), {}
    for rel in bench.MANIFEST:
        kind = bench._group(rel)
        if kind is None or (only and kind not in only):
            continue
        key = rel.split("/")[0]
        contract = contracts[key]
        anon, real, planned = material[key]
        row = {"kind": kind, "random": [], "planner": [], "explorer": []}
        for s in bench.SEEDS:
            impl = load(bench.BASE / rel, f"impl_{key}_{Path(rel).stem}_{s}")
            funcs = {n: getattr(impl, n) for n in machine.function_names(contract)}
            reduced = machine.Reduced(contract, conjuration._type_check, funcs)

            def judged(inp):
                """Return (trace, rule that failed or None), running the candidate once per rule that needs it."""
                try:
                    out = reduced.call(**copy.deepcopy(inp))
                except Exception:
                    return None, "protocol"
                for rule in reduced.RULES:
                    try:
                        if not rule["check"](copy.deepcopy(inp), copy.deepcopy(out)):
                            return out, rule["id"]
                    except Exception:
                        return out, rule["id"]
                return out, None

            def first(inputs):
                for count, inp in enumerate(inputs, 1):
                    rule = judged(inp)[1]
                    if rule:
                        return [rule, count]
                return None

            class Caught(BaseException):
                pass

            used = [0]

            def run(seq):
                used[0] += 1
                out, rule = judged(real(seq))
                if rule:
                    raise Caught(rule)
                return out

            random_hit = None
            if not args.skip_random:
                caught, how = machine.quick_judge(contract, funcs, bench.PER_RULE, (), conjuration._type_check, seed=s)
                random_hit = how if caught else None
            try:
                tried = explore(copy.deepcopy(anon), run, plans, s)
                if len(tried) > plans or not all(bench._valid(anon, q) for q in tried):
                    raise SystemExit("explorer broke the generator contract")
                explored = None
            except Caught as hit:
                explored = [str(hit), used[0]]
            row["random"].append(random_hit)
            row["planner"].append(first(planned[s]))
            row["explorer"].append(explored)
        rows[f"{key}/{Path(rel).stem}"] = row

    def caught(row, arm):
        return all(r or a for r, a in zip(row["random"], row[arm]))

    table = {}
    for row in rows.values():
        cell = table.setdefault(row["kind"], {"cases": 0, "planner": 0, "explorer": 0})
        cell["cases"] += 1
        for arm in ("planner", "explorer"):
            cell[arm] += caught(row, arm)
    result = {"benchmark": "examples/vassago_machine5/contract.py", "sequences_per_arm": plans,
              "seeds": list(bench.SEEDS), "random_phase": not args.skip_random, "by_group": table, "cases": rows}
    for kind, cell in table.items():
        print(f"{kind:8} cases {cell['cases']:3}   planner {cell['planner']:3}   explorer {cell['explorer']:3}")
    print(f"{time.time() - started:.0f} seconds")
    if args.out:
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

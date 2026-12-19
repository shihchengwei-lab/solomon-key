"""Beck vs Zagan: archived refinements and bounded AST edits, judged on the same inputs."""
import argparse
import ast
import copy
import json
from pathlib import Path
import random

from goetia.hunters.vassago_v2 import generate_inputs
from goetia.zagan import size

ROOT = Path(__file__).resolve().parent
RUNS = {"offering": "20261218-220350", "rituals": "20261218-220419",
        "merit": "20261218-220538", "poem": "20261218-221211", "hours": "20261218-221211"}
ROUNDS = 6
MAX_TRIALS = 24
TRAIN_SEEDS = (5, 29)
FINAL_SEEDS = (131, 293)
ROWS_PER_SEED = 96


def _same(a, b):
    return ast.dump(a) == ast.dump(b)


def _return_expr(node):
    return node.value if isinstance(node, ast.Return) and node.value is not None else None


def proposals(code):
    """Enumerate single local, structure-preserving edits to curated fixtures."""
    tree = ast.parse(code)
    nodes = list(ast.walk(tree))
    for at, parent in enumerate(nodes):
        for field in ("body", "orelse"):
            suite = getattr(parent, field, None)
            if not isinstance(suite, list):
                continue
            for i, node in enumerate(suite):
                following = suite[i + 1] if i + 1 < len(suite) else None
                for take, replacement, edit in _edits(node, following, nodes):
                    candidate = copy.deepcopy(tree)
                    target = list(ast.walk(candidate))[at]
                    getattr(target, field)[i:i + take] = [copy.deepcopy(replacement)]
                    yield edit, ast.unparse(ast.fix_missing_locations(candidate)) + "\n"


def _edits(node, following, nodes):
    if isinstance(node, ast.If) and len(node.body) == 1:
        inner = node.body[0]
        if not node.orelse and isinstance(inner, ast.If) and not inner.orelse:
            yield 1, ast.If(ast.BoolOp(ast.And(), [node.test, inner.test]), inner.body, []), "合併巢狀條件"
        other = (node.orelse[0] if len(node.orelse) == 1 else
                 following if not node.orelse else None)
        left, right = _return_expr(inner), _return_expr(other)
        if left is not None and right is not None:
            count = 1 if node.orelse else 2
            replacement = ast.IfExp(node.test, left, right)
            if (isinstance(left, ast.Constant) and isinstance(right, ast.Constant)
                    and left.value is True and right.value is False):
                replacement = ast.UnaryOp(ast.Not(), ast.UnaryOp(ast.Not(), node.test))
            if (isinstance(left, ast.Constant) and isinstance(right, ast.Constant)
                    and left.value is False and right.value is True):
                replacement = ast.UnaryOp(ast.Not(), node.test)
            yield count, ast.Return(replacement), "合併回傳分支"
        if (not node.orelse and isinstance(following, ast.If) and not following.orelse
                and len(following.body) == 1 and isinstance(inner, ast.Return)
                and _same(inner, following.body[0])):
            combined = ast.BoolOp(ast.Or(), [node.test, following.test])
            yield 2, ast.If(combined, node.body, []), "合併同結果條件"

    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        name = node.targets[0].id
        used = [n for n in nodes if isinstance(n, ast.Name) and n.id == name]
        if len(used) != 2:
            return
        if isinstance(following, ast.Return) and _name(following.value, name):
            yield 2, ast.Return(node.value), "移除只回傳一次的中間值"
        if isinstance(following, ast.For) and _name(following.iter, name):
            yield 2, ast.For(following.target, node.value, following.body, following.orelse), "內聯只使用一次的迭代來源"


def _name(expr, name):
    return isinstance(expr, ast.Name) and expr.id == name


def _load_func(code, name):
    # Only the ten checked-in comparison artifacts and AST edits of the five
    # base artifacts are executed by the CLI. This is not a general sandbox.
    env = {"__name__": "refinement_fixture"}
    exec(compile(code, "<curated refinement fixture>", "exec"), env)
    return env[name]


def _observation(func, row):
    args = copy.deepcopy(row)
    try:
        value = func(**args)
        result = ("return", type(value).__name__, repr(value))
    except Exception as e:
        result = ("raises", type(e).__name__, repr(e.args))
    return result, args


def check(code, name, rows, reference, rules):
    func = _load_func(code, name)
    for index, (row, in_contract) in enumerate(rows):
        actual = _observation(func, row)
        if actual != reference[index]:
            return {"row": row, "reason": "行為不同", "actual": actual[0],
                    "expected": reference[index][0], "in_contract": in_contract}
        if in_contract:
            try:
                output = func(**copy.deepcopy(row))
                broken = [rule["id"] for rule in rules
                          if not rule["check"](copy.deepcopy(row), copy.deepcopy(output))]
            except Exception as e:
                broken = [type(e).__name__]
            if broken:
                return {"row": row, "reason": "契約檢查未過", "rules": broken}
    return None


def search(base, check_candidate):
    champion, history = base, []
    tried = 0
    seen = {ast.dump(ast.parse(base))}
    for _ in range(ROUNDS):
        best = champion
        selected = None
        trials = 0
        for name, source in proposals(champion):
            if tried == MAX_TRIALS:
                break
            key = ast.dump(ast.parse(source))
            if key in seen or size(source) >= size(champion):
                continue
            tried += 1
            trials += 1
            seen.add(key)
            if check_candidate(source) is None and size(source) < size(best):
                best, selected = source, name
        history.append({"tested": trials, "edit": selected, "size": size(best)})
        if best == champion or tried == MAX_TRIALS:
            champion = best
            break
        champion = best
    return champion, history


def _extras(problem):
    # Explicit pre-existing input-validation behavior, separate from contract.
    if problem == "offering":
        return ({"total": 5, "temples": 0}, {"total": -1, "temples": 3})
    if problem == "merit":
        return ({"total": 1, "weights": []}, {"total": 1, "weights": [0]},
                {"total": 3, "weights": [-1, 2]}, {"total": -1, "weights": [1]})
    return ()


def _final_edges(problem):
    if problem == "offering":
        return [{"total": t, "temples": k} for k in (1, 2, 59, 60) for t in (0, k - 1, k, k + 1, 100000)]
    if problem == "merit":
        return [{"total": t, "weights": list(w)} for t in (0, 1, 23, 10**12)
                for w in ((1,), (0, 1), (999999, 1000000), (1, 0, 1))]
    if problem == "rituals":
        return [{"sessions": seq} for seq in ([], [(0, 1)], [(0, 100), (2, 3)],
                                             [(9, 12), (6, 9), (0, 1)], [(0, 1), (1, 2), (2, 3)])]
    if problem == "poem":
        return [{"text": text, "width": w} for text in ("", "甲。」「乙", "ab甲，cd", "ab。甲！", "甲乙。」丙丁")
                for w in (4, 5, 14)]
    return [{"hours": [None] * 6 + [(1320, 120)], "day": d, "minute": m}
            for d in (0, 5, 6) for m in (0, 119, 120, 121, 1319, 1320, 1439)]


def _structured_intervals(seed):
    # Arbitrary pairs from the generic generator are mostly unusable for a
    # list of many intervals. Add uneven, guaranteed valid lists per seed.
    rng = random.Random(seed)
    for n in range(1, 26):
        for max_width in (5, 180):
            items = []
            for _ in range(n):
                start = rng.randrange(360)
                end = min(360, start + rng.randint(1, max_width))
                items.append((start, end))
            yield {"sessions": items}


def _rows(problem, spec, contract, final):
    seeds = FINAL_SEEDS if final else TRAIN_SEEDS
    rows = [row for seed in seeds for row in generate_inputs(spec["schema"], ROWS_PER_SEED, seed)
            if spec["valid"](row)]
    if problem == "rituals":
        rows.extend(row for seed in seeds for row in _structured_intervals(seed))
    examples = _final_edges(problem) if final else [i for i, _ in contract.EXAMPLES]
    seen = ({json.dumps(row, sort_keys=True) for row, _ in _rows(problem, spec, contract, final=False)}
            if final else set())
    unique = []
    for row in examples + rows:
        key = json.dumps(row, sort_keys=True)
        if key not in seen:
            seen.add(key)
            unique.append((row, True))
    return unique + ([(r, False) for r in _extras(problem)] if final else [])


def campaign():
    from examples.vassago import contract as bench

    frozen = []
    for problem, stamp in RUNS.items():
        path = ROOT / "examples" / problem
        contract = bench._load(path / "contract.py", f"refine_{problem}")
        base = (path / "runs" / stamp / "attempt_1.py").read_text(encoding="utf-8")
        zagan = (path / "runs" / stamp / "refined.py").read_text(encoding="utf-8")
        spec = bench.PROBLEMS[problem]
        name = contract.NAME
        rows = _rows(problem, spec, contract, final=False)
        f = _load_func(base, name)
        reference = [_observation(f, row) for row, _ in rows]
        beck, history = search(base, lambda code: check(code, name, rows, reference, contract.RULES))
        frozen.append((problem, spec, contract, base, zagan, beck, history))

    results = {}
    for problem, spec, contract, base, zagan, beck, history in frozen:
        rows = _rows(problem, spec, contract, final=True)
        func = _load_func(base, contract.NAME)
        reference = [_observation(func, row) for row, _ in rows]
        base_failure = check(base, contract.NAME, rows, reference, contract.RULES)
        entries = {}
        for contestant, code in (("zagan", zagan), ("beck", beck)):
            failure = check(code, contract.NAME, rows, reference, contract.RULES)
            accepted = base_failure is None and failure is None and size(code) < size(base)
            entries[contestant] = {"proposal_nodes": size(code), "accepted": accepted,
                                   "effective_nodes": size(code) if accepted else size(base),
                                   "failure": failure}
        z, b = entries["zagan"]["effective_nodes"], entries["beck"]["effective_nodes"]
        results[problem] = {"heldout_inputs": len(rows), "base_nodes": size(base),
                            "base_failure": base_failure, **entries, "beck_rounds": history,
                            "winner": "ineligible" if base_failure else "beck" if b < z else "zagan" if z < b else "tie"}
    tally = {name: sum(v["winner"] == name for v in results.values())
             for name in ("beck", "zagan", "tie", "ineligible")}
    return {"format": "ragnarok-beck-1", "zagan": "checked-in refinement replay",
            "train_seeds": TRAIN_SEEDS, "final_seeds": FINAL_SEEDS, "rows_per_seed": ROWS_PER_SEED,
            "bench": results, "tally": tally}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = campaign()
    encoded = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(encoded + "\n")
    if args.json:
        print(encoded)
    else:
        print("【Beck vs 扎岡】同一個起點、同一批行為與契約測試")
        for key, row in report["bench"].items():
            print(f"{key}: {row['base_nodes']} → Beck {row['beck']['effective_nodes']} / "
                  f"扎岡 {row['zagan']['effective_nodes']}，{row['winner']}")
        print(report["tally"])


if __name__ == "__main__":
    main()

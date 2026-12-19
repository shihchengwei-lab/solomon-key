"""瓦爾哈拉：以同一批契約實作比較瓦沙克的出題策略。"""
import argparse
import copy
import json
from functools import lru_cache
from pathlib import Path

from goetia.hunters.vassago_v2 import generate_inputs

ROOT = Path(__file__).resolve().parent
BUDGET = 32
PASSES = 2
TRAIN = (0, 1, 2, 3)
HOLDOUT = (101, 307, 911, 2027)
MOVES = ("cross", "near", "zero", "spread", "touching")


def _probes(schema, lo_row, hi_row, move):
    for name, spec in schema["fields"].items():
        if spec["type"] != "int":
            continue
        lo, hi = spec["min"], spec["max"]
        if move == "cross":
            yield {**lo_row, name: hi}
            yield {**hi_row, name: lo}
        elif move == "near":
            yield {**lo_row, name: min(lo + 1, hi)}
            yield {**hi_row, name: max(lo, hi - 1)}
        elif lo <= 0 <= hi:
            yield {**hi_row, name: 0}
            yield {**lo_row, name: 0}


def _touching(schema, row):
    """Exercise shared boundaries in variable-length lists of integer pairs."""
    for name, spec in schema["fields"].items():
        if spec["type"] != "list" or not spec["min_size"] <= 2 <= spec["max_size"]:
            continue
        element = spec["of"]
        if element["type"] != "tuple" or len(element["items"]) != 2:
            continue
        left, right = element["items"]
        if left["type"] != "int" or right["type"] != "int":
            continue
        low = max(left["min"] + 1, right["min"])
        high = min(left["max"], right["max"] - 1)
        if low <= high:
            mid = (low + high) // 2
            for pairs in ([(mid - 1, mid), (mid, mid + 1)],
                          [(mid, mid + 1), (mid - 1, mid)]):
                yield {**row, name: pairs}


def _spread(rows):
    """Round-robin distinct input shapes, preserving every generated row."""
    def shape(value):
        if type(value) in (int, bool):
            return type(value).__name__, value
        if isinstance(value, (list, str, tuple)):
            return type(value).__name__, len(value)
        return type(value).__name__, None

    # Interleave duplicate shapes instead of spending early draws on them.
    seen = {}
    ranks = []
    for row in rows:
        key = tuple(shape(value) for value in row.values())
        rank = seen.get(key, 0)
        ranks.append((rank, row))
        seen[key] = rank + 1
    return [row for _, row in sorted(ranks, key=lambda item: item[0])]


def make_generator(profile):
    """Wrap actual v2; spend the same number of draws, not extra test budget."""
    profile = tuple(profile)
    if len(profile) > PASSES or len(set(profile)) != len(profile) or not set(profile) <= set(MOVES):
        raise ValueError("無效的英靈出題策略")

    def generate(schema, n, seed):
        rows = generate_inputs(schema, n, seed)
        if len(rows) <= 2 or not profile:
            return rows
        for move in profile:
            if move == "spread":
                rows = rows[:2] + _spread(rows[2:])
                continue
            if move == "touching":
                probes = list(_touching(schema, rows[0]))[:len(rows) - 2]
                if probes:
                    rows = rows[:-len(probes)] + probes
                continue
            probes = []
            for row in _probes(schema, rows[0], rows[1], move):
                if row not in rows[:2] and row not in probes:
                    probes.append(row)
            probes = probes[:len(rows) - 2]
            rows = rows[:2] + probes + rows[2:len(rows) - len(probes)]
        return copy.deepcopy(rows)

    return generate


@lru_cache(maxsize=1)
def _fixtures():
    from examples.vassago import contract as bench
    cases = {}
    # Respect the original fixed bench manifest. Do not discover extra fixtures by glob.
    import hashlib
    for rel, expected in bench.MANIFEST.items():
        if hashlib.sha256((ROOT / "examples" / rel).read_bytes()).hexdigest() != expected:
            raise ValueError(f"題庫檔案不符：{rel}")
    for problem, spec in bench.PROBLEMS.items():
        contract = bench._load(bench.BASE / problem / "contract.py", f"arena_{problem}")
        prefix = f"vassago/bench/{problem}/"
        cases[problem] = (spec, contract, [
            (Path(rel).stem, getattr(bench._load(bench.BASE / rel, Path(rel).stem), spec["func"]))
            for rel in sorted(bench.MANIFEST) if rel.startswith(prefix)
        ])
    return bench, cases


def evaluate(profile, phase, *, generator=None):
    bench, cases = _fixtures()
    gen = generator if generator is not None else make_generator(profile)
    seeds, bad = (TRAIN, "wrong__") if phase == "train" else (HOLDOUT, "heldout__")
    data = {}
    for problem, (spec, contract, fixtures) in cases.items():
        for seed in seeds:
            schema = spec["schema"]
            rows = gen(copy.deepcopy(schema), BUDGET, seed)
            if rows != gen(copy.deepcopy(schema), BUDGET, seed):
                raise ValueError(f"{problem}/{seed}：出題結果不可重現")
            if len(rows) != BUDGET or not all(bench._ok_record(schema, row) for row in rows):
                raise ValueError(f"{problem}/{seed}：出題數量或格式不符")
            for name, impl in fixtures:
                if not name.startswith(("correct__", bad)):
                    continue
                first = next((i for i, row in enumerate(rows, 1)
                              if spec["valid"](row) and bench._violates(contract, impl, row)), None)
                key = f"{problem}/{name}@{seed}"
                data[key] = (name.startswith("correct__"), first)
    return data


def summarize(data):
    wrong = [at for correct, at in data.values() if not correct]
    return {"caught": sum(at is not None for at in wrong), "total": len(wrong),
            "false_alarms": sum(correct and at is not None for correct, at in data.values()),
            "draw_cost": sum(at if at is not None else BUDGET for at in wrong)}


def rank(data):
    score = summarize(data)
    return score["caught"], -score["draw_cost"]


def wins(challenger, incumbent):
    if challenger.keys() != incumbent.keys():
        raise ValueError("兩版題庫不同，不能比較")
    if any(correct and at is not None for correct, at in challenger.values()):
        return False
    if any(not correct and at is not None and challenger[key][1] is None
           for key, (correct, at) in incumbent.items()):
        return False
    return rank(challenger) > rank(incumbent)


def _regression(profile, *, factory=make_generator, baseline=()):
    from examples.vassago import contract as bench
    results = {}
    for name, configuration in (("baseline", baseline), ("contender", profile)):
        report = bench.BENCHMARK(factory(configuration))
        results[name] = report
    a, b = results["contender"], results["baseline"]
    missed = sorted(key for key, detail in b["details"].items()
                    if detail["caught"] and detail["kind"] != "correct"
                    and not a["details"].get(key, {}).get("caught"))
    return {"passed": a["passed"] and b["passed"] and not missed,
            "baseline": b["summary"], "contender": a["summary"],
            "missed": missed, "reasons": a["reasons"] + b["reasons"]}


def duel(evaluator=evaluate, regression=_regression):
    incumbent = ()
    original = train = evaluator(incumbent, "train")
    rounds = []
    for _ in range(PASSES):
        best, best_train = incumbent, train
        attempts = []
        for move in MOVES:
            if move in incumbent:
                continue
            candidate = incumbent + (move,)
            score = evaluator(candidate, "train")
            qualifying = wins(score, train)
            attempts.append({"profile": candidate, "score": summarize(score), "qualifies": qualifying})
            if qualifying and rank(score) > rank(best_train):
                best, best_train = candidate, score
        rounds.append({"incumbent": incumbent, "challengers": attempts, "winner": best})
        if best == incumbent:
            break
        incumbent, train = best, best_train

    # The contender is fixed before scoring the reserved phase. Do not try a
    # runner-up if it loses; this phase is an acceptance gate, not tuning data.
    base_holdout = evaluator((), "holdout")
    contender_holdout = evaluator(incumbent, "holdout") if incumbent else base_holdout
    passed_holdout = bool(incumbent) and wins(contender_holdout, base_holdout)
    original_bench = regression(incumbent) if passed_holdout else None
    accepted = passed_holdout and original_bench["passed"]
    changed = {key: [at, contender_holdout[key][1]]
               for key, (correct, at) in base_holdout.items()
               if not correct and at != contender_holdout[key][1]}
    return {"format": 1, "budget": BUDGET, "train_seeds": TRAIN, "holdout_seeds": HOLDOUT,
            "rounds": rounds, "contender_profile": incumbent,
            "train": {"baseline": summarize(original), "contender": summarize(train)},
            "holdout": {"baseline": summarize(base_holdout), "contender": summarize(contender_holdout)},
            "holdout_changes": changed, "original_benchmark": original_bench,
            "accepted": accepted, "selected_profile": incumbent if accepted else ()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    trial = sub.add_parser("trial", help="訓練、驗收，輸出可重跑的結果")
    trial.add_argument("--out", type=Path, help="另存 JSON；不覆寫同名檔")
    draw = sub.add_parser("draw", help="用驗收後留下的策略出題")
    draw.add_argument("report", type=Path)
    draw.add_argument("schema", type=Path, help="JSON 輸入格式")
    draw.add_argument("--n", type=int, default=BUDGET)
    draw.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    if args.command == "trial":
        result = json.dumps(duel(), indent=2, ensure_ascii=False)
        if args.out:
            with args.out.open("x", encoding="utf-8") as output:
                output.write(result + "\n")
    else:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        if report.get("format") != 1:
            parser.error("不支援的報告版本")
        generate = make_generator(report["selected_profile"] if report["accepted"] else ())
        schema = json.loads(args.schema.read_text(encoding="utf-8"))
        result = json.dumps(generate(schema, args.n, args.seed), ensure_ascii=False)
    print(result)


if __name__ == "__main__":
    main()

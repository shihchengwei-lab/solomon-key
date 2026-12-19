"""從出題器漏掉的反例，自動合成可重用的整數關係，再跨任務驗收。"""
import argparse
import copy
import json
from collections import defaultdict
from itertools import combinations, islice, product
from pathlib import Path
from typing import NamedTuple

import valhalla

INCUMBENT = ("touching", "spread")  # 驗收通過的 d6b3289 版本
BUDGET = valhalla.BUDGET
TRAIN_SEEDS = (3, 19, 47, 89)
TRANSFER_SEEDS = (113, 229, 383, 619)
SLOPES = (1, 2, 3)
MAX_RELATIONS = 3
MAX_SEARCH = 4096  # per missed training fixture per run


class Case(NamedTuple):
    name: str
    fields: dict
    reference: object
    mutant: object


def training_cases():
    return (
        Case("credit/threshold", {"spent": (10, 40), "minimum": (22, 58)},
             lambda x, y: 5 if x >= y else 0,
             lambda x, y: 5 if x > y else 0),
        Case("subscription/grace", {"expires": (33, 66), "today": (49, 79)},
             lambda x, y: y <= x + 7,
             lambda x, y: y < x + 7),
        Case("packing/double-unit", {"per_box": (8, 36), "stock": (22, 73)},
             lambda x, y: y // x,
             lambda x, y: y // x - (y == 2 * x)),
    )


def schema_for(case):
    return {"fields": {k: {"type": "int", "min": a, "max": b} for k, (a, b) in case.fields.items()}}


def relation_probes(schema, anchor, rule):
    """Instantiate a learned relation using only the target schema."""
    slope, delta = rule
    fields = [(k, s) for k, s in schema["fields"].items()
              if s["type"] == "int" and s.get("min") is not None and s.get("max") is not None]
    for (x, a), (y, b) in product(fields, repeat=2):
        if x == y:
            continue
        low = max(a["min"], -(-(b["min"] - delta) // slope))
        high = min(a["max"], (b["max"] - delta) // slope)
        if low <= high:
            point = (low + high) // 2
            yield {**anchor, x: point, y: slope * point + delta}


def make_generator(relations):
    """Compile a data-only profile into the same callable interface as v2."""
    relations = tuple(tuple(rule) for rule in relations)
    if (len(relations) > MAX_RELATIONS
            or any(len(rule) != 2 or any(type(v) is not int for v in rule)
                   or rule[0] not in SLOPES or abs(rule[1]) > 32 for rule in relations)
            or len(set(relations)) != len(relations)):
        raise ValueError("無效的學習策略")
    base = valhalla.make_generator(INCUMBENT)

    def generate(schema, n, seed):
        rows = base(schema, n, seed)
        if len(rows) <= 2:
            return rows
        probes = []
        for rule in relations:
            for row in relation_probes(schema, rows[0], rule):
                if row not in rows and row not in probes:
                    probes.append(copy.deepcopy(row))
        probes = probes[:min(8, len(rows) - 2)]
        return rows[:-len(probes)] + probes if probes else rows

    return generate


def score(cases, seeds, relations=(), *, generator=None):
    generate = generator if generator is not None else make_generator(relations)
    results = {}
    for case in cases:
        schema = schema_for(case)
        for seed in seeds:
            rows = generate(schema, BUDGET, seed)
            if len(rows) != BUDGET or rows != generate(schema, BUDGET, seed):
                raise ValueError("固定預算或重跑檢查未通過")
            first = None
            for index, row in enumerate(rows, 1):
                if row.keys() != case.fields.keys() or any(
                    type(v) is not int or not case.fields[k][0] <= v <= case.fields[k][1]
                    for k, v in row.items()
                ):
                    raise ValueError("出題超出契約範圍")
                args = [row[k] for k in case.fields]
                expected = case.reference(*args)
                if first is None and expected != case.mutant(*args):
                    first = index
            results[f"{case.name}@{seed}"] = (False, first)
    return results


def mine(case):
    """Read only training behavior. Bounded enumeration locates missed witnesses."""
    evidence = defaultdict(set)
    inspected = 0
    domain = (range(a, b + 1) for a, b in case.fields.values())
    for args in islice(product(*domain), MAX_SEARCH):
        inspected += 1
        if case.reference(*args) == case.mutant(*args):
            continue
        for a, b in combinations(args, 2):
            for x, y in ((a, b), (b, a)):
                for slope in SLOPES:
                    delta = y - slope * x
                    if abs(delta) <= 32:
                        evidence[slope, delta].add(x)
    # Multiple distinct x witnesses distinguish an observed relation from a
    # formula that merely passes through a single counterexample.
    return {rule: len(xs) for rule, xs in evidence.items() if len(xs) >= 3}, inspected


def mutation_summary(data):
    return {key: value for key, value in valhalla.summarize(data).items()
            if key != "false_alarms"}  # these fixtures compare mutants to an oracle, not correct alternatives


def search(cases, seeds=TRAIN_SEEDS):
    profile = ()
    baseline = current = score(cases, seeds, profile)
    seen = {}
    rounds = []
    oracle_inputs = 0
    for _ in range(MAX_RELATIONS):
        for case in cases:
            if case.name not in seen and any(current[f"{case.name}@{seed}"][1] is None for seed in seeds):
                seen[case.name], inspected = mine(case)
                oracle_inputs += inspected
        candidates = sorted(set().union(*(set(e) for e in seen.values())) - set(profile))
        best, best_score = profile, current
        for rule in candidates:
            challenger = profile + (rule,)
            result = score(cases, seeds, challenger)
            if valhalla.wins(result, current) and valhalla.rank(result) > valhalla.rank(best_score):
                best, best_score = challenger, result
        rounds.append({"attempted": len(candidates), "profile": best, "score": mutation_summary(best_score)})
        if best == profile:
            break
        profile, current = best, best_score
    evidence = [{"relation": rule, "training_witnesses": {
        name: found[rule] for name, found in seen.items() if rule in found}} for rule in profile]
    return profile, {"baseline": mutation_summary(baseline), "contender": mutation_summary(current),
                     "rounds": rounds, "oracle_inputs": oracle_inputs, "learned_from": evidence}


def original_gate(profile):
    gen = make_generator(profile)
    def keeps(old, new):
        return old.keys() == new.keys() and all(
            (not correct or new[key][1] is None)
            and (correct or at is None or new[key][1] is not None)
            for key, (correct, at) in old.items()
        )
    compact = {}
    for phase in ("train", "holdout"):
        before = valhalla.evaluate(INCUMBENT, phase)
        after = valhalla.evaluate(INCUMBENT, phase, generator=gen)
        missed = [key for key, (correct, at) in before.items()
                  if not correct and at is not None and after.get(key, (False, None))[1] is None]
        compact[phase] = {"passed": keeps(before, after), "missed": missed,
                          "before": valhalla.summarize(before), "after": valhalla.summarize(after)}
    full = valhalla._regression(profile, factory=make_generator, baseline=())
    return {"passed": full["passed"] and all(x["passed"] for x in compact.values()),
            "compact": compact, "full": full}


def _load_holdout():
    from experiments.valhalla_transfer import holdout_cases
    return holdout_cases()


def run(load_holdout=_load_holdout, regression=original_gate):
    profile, train = search(training_cases())
    # The proposal is finalized before the reserved suite is loaded. This
    # process is not a secrecy or isolation boundary against arbitrary code.
    cases = load_holdout()
    baseline = score(cases, TRANSFER_SEEDS, ())
    contender = score(cases, TRANSFER_SEEDS, profile)
    transfer_passed = bool(profile) and valhalla.wins(contender, baseline)
    gate = regression(profile) if transfer_passed else None
    accepted = transfer_passed and gate["passed"]
    return {"format": "valhalla-learn-1", "budget": BUDGET, "incumbent": INCUMBENT,
            "train_seeds": TRAIN_SEEDS, "transfer_seeds": TRANSFER_SEEDS,
            "training": train, "contender": profile,
            "transfer": {"baseline": mutation_summary(baseline), "contender": mutation_summary(contender),
                         "changes": {k: [at, contender[k][1]] for k, (_, at) in baseline.items()
                                     if at != contender[k][1]}},
            "original_gate": gate, "accepted": accepted,
            "selected_relations": profile if accepted else ()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    trial = sub.add_parser("trial")
    trial.add_argument("--out", type=Path)
    draw = sub.add_parser("draw")
    draw.add_argument("report", type=Path)
    draw.add_argument("schema", type=Path)
    draw.add_argument("--n", type=int, default=BUDGET)
    draw.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    if args.command == "trial":
        result = run()
        if args.out:
            with args.out.open("x", encoding="utf-8") as output:
                json.dump(result, output, indent=2, ensure_ascii=False)
                output.write("\n")
    else:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        if report.get("format") != "valhalla-learn-1":
            parser.error("報告版本不符")
        gen = make_generator(report["selected_relations"] if report["accepted"] else ())
        result = gen(json.loads(args.schema.read_text(encoding="utf-8")), args.n, args.seed)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

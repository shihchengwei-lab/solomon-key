"""Dijkstra vs Caim: fill an equal proposal budget, then judge with counterexamples."""
import argparse
from functools import lru_cache
import hashlib
import itertools
import json
from pathlib import Path

from experiments.caim_cases import training as synthetic_training
from goetia.caim import _mutants, _passes as caim_passes
from goetia.hunters.caim_v4 import propose_alternatives as caim_v4

BUDGET = 500
ROUND_LIMIT = 8
STEPS = range(1, 17)
ROOT = Path(__file__).resolve().parent


def proposals(value, moves=()):
    """No input, hidden rule, oracle or case name is passed to either proposer."""
    extra = (out for move in moves for out in transform(value, move))
    raw = itertools.chain(extra, _mutants(value), caim_v4(value))
    results = []
    for out in raw:
        if out != value and out not in results:
            results.append(out)
            if len(results) == BUDGET:
                break
    return results


def transform(value, move):
    # DSL: move all integer leaves together, or move quantity between two.
    # Preserve the output container and only accept exact integer leaves.
    kind, d = move
    if type(value) not in (list, tuple) or not value or not all(type(x) is int for x in value):
        return
    for delta in (d, -d):
        if kind == "shift":
            yield type(value)(x + delta for x in value)
        elif kind == "transfer":
            for i, j in itertools.combinations(range(len(value)), 2):
                row = list(value)
                row[i] += delta
                row[j] -= delta
                yield type(value)(row)


def passes(rules, value):
    for _, check in rules:
        try:
            if not check(value):
                return False
        except (TypeError, ValueError, IndexError, ZeroDivisionError, AttributeError):
            return False
    return True


def judge(cases, moves):
    hits, false = {}, {}
    for case in cases:
        weakened = tuple((name, check) for name, check in case.rules if name != case.omitted)
        if (len(weakened) != len(case.rules) - 1 or not passes(case.rules, case.expected)
                or case.expected == case.witness or passes(case.rules, case.witness)
                or not passes(weakened, case.witness)):
            raise ValueError(f"契約案例無效：{case.name}")
        alts = proposals(case.expected, moves)
        hits[case.name] = next(((a,) for a in alts if passes(weakened, a)), ())
        false[case.name] = next(((a,) for a in alts if passes(case.rules, a)), ())
    return hits, false


def defects(outcome):
    return {name for name, witness in outcome[0].items() if witness}


def improves(before, after):
    return defects(before) < defects(after) and not any(after[1].values())


def infer(case):
    """Search the bounded grammar for a witness on a missed training omission."""
    weakened = tuple((name, check) for name, check in case.rules if name != case.omitted)
    found = set()
    attempts = 0
    for move in itertools.product(("shift", "transfer"), STEPS):
        for out in transform(case.expected, move):
            attempts += 1
            if out != case.expected and passes(weakened, out) and not passes(case.rules, out):
                found.add(move)
                break
    return found, attempts


@lru_cache(maxsize=1)
def old_contracts():
    from examples.caim4 import contract as bench
    for rel, expected in bench.MANIFEST.items():
        if hashlib.sha256((ROOT / "examples" / rel).read_bytes()).hexdigest() != expected:
            raise ValueError(f"原題庫有異動：{rel}")
    return tuple((name, bench._load(bench.BASE / name / "contract.py", f"duel_{name}"))
                 for name in bench.GATE + bench.HELDOUT)


def old_check(moves):
    detected, false = set(), set()
    for name, contract in old_contracts():
        examples = [(inp, proposals(exp, moves)) for inp, exp in contract.EXAMPLES]
        # Evaluate each proposal exactly once against all rules. A proposal
        # witnesses an omitted rule iff it fails exactly that one rule.
        for inp, choices in examples:
            for out in choices:
                failed = []
                for rule in contract.RULES:
                    if not caim_passes(rule, inp, out):
                        failed.append(rule["id"])
                        if len(failed) > 1:
                            break
                if not failed:
                    false.add(name)
                elif len(failed) == 1:
                    detected.add(f"{name}/{failed[0]}")
    return detected, false


def evolve(cases, guard=old_check):
    moves = ()
    initial = current = judge(cases, moves)
    initial_old, original_false = guard(moves)
    if original_false:
        raise ValueError(f"原凱姆放行完整契約：{sorted(original_false)}")
    current_old = initial_old
    evidence, rounds = {}, []
    oracle_inputs = 0
    for index in range(1, ROUND_LIMIT + 1):
        for case in cases:
            if case.name not in defects(current) and case.name not in evidence:
                evidence[case.name], inspected = infer(case)
                oracle_inputs += inspected
        eligible = sorted(set().union(*evidence.values()) - set(moves))
        best, evaluated, rejected = None, 0, 0
        for move in eligible:
            trial = moves + (move,)
            result = judge(cases, trial)
            evaluated += 1
            if not improves(current, result):
                continue
            old, false = guard(trial)
            if not current_old <= old or false:
                rejected += 1
                continue
            if best is None or len(defects(result)) > len(defects(best[1])):
                best = trial, result, old
        if best:
            moves, current, current_old = best
        rounds.append({"round": index, "candidates": evaluated, "regressions": rejected,
                       "promoted": bool(best), "moves": moves, "found": len(defects(current))})
        if best is None:
            break
    return moves, {"rounds": rounds, "oracle_proposals": oracle_inputs,
                   "training_before": len(defects(initial)), "training_after": len(defects(current)),
                   "old_before": sorted(initial_old), "old_after": sorted(current_old)}


def _final():
    from experiments.caim_final import final_cases
    return final_cases()


def campaign(load_final=_final, guard=old_check):
    moves, train = evolve(synthetic_training(), guard)
    cases = load_final()
    before, after = judge(cases, ()), judge(cases, moves)
    winner = bool(moves) and improves(before, after)
    return {"format": "ragnarok-caim-1", "budget_per_example": BUDGET, "evolution": train,
            "final": {"total_omissions": len(cases), "complete_controls": len(cases),
                      "caim": len(defects(before)), "einherjar": len(defects(after)),
                      "gained": sorted(defects(after) - defects(before)),
                      "lost": sorted(defects(before) - defects(after)),
                      "caim_false_alarms": sorted(k for k, v in before[1].items() if v),
                      "einherjar_false_alarms": sorted(k for k, v in after[1].items() if v),
                      "cases": {case.name: {"expected": case.expected, "omitted_rule": case.omitted,
                                           "caim": before[0][case.name], "einherjar": after[0][case.name]}
                                for case in cases}},
            "promoted": winner, "entrant": moves, "selected": moves if winner else ()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = campaign()
    encoded = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        with args.out.open("x", encoding="utf-8") as f:
            f.write(encoded + "\n")
    if args.json:
        print(encoded)
    else:
        f = result["final"]
        print(f"【Dijkstra vs 凱姆】每個範例最多 {BUDGET} 個提案")
        for row in result["evolution"]["rounds"]:
            print(f"第 {row['round']} 輪：{row['candidates']} 位挑戰者；目前抓到 {row['found']} 條訓練漏規則")
        n = f["total_omissions"]
        print(f"決戰：凱姆 {f['caim']}/{n}，英靈 {f['einherjar']}/{n}；"
              f"完整契約誤報 {len(f['caim_false_alarms'])} / {len(f['einherjar_false_alarms'])}")
        print("女武神授位。" if result["promoted"] else "女武神未授位，保留凱姆。")


if __name__ == "__main__":
    main()

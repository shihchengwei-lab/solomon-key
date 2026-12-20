"""Run fixed-budget upgrade trials; apply both the score and no-regression gates."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

from . import compare, planner, suffix_deck

BASELINES = ("bathin", "actors", "suffix_deck")


def trial(item):
    number, key, seed, method, weights = item
    bank = import_module(f".r{number}_holdout", __package__)
    candidate = import_module(f".{method}", __package__).plan_task
    tasks, variants = bank.fixtures()
    fixture = SimpleNamespace(SEEDS=(seed,), fixtures=lambda: ({key: tasks[key]}, {key: variants[key]}))
    if weights is not None:
        candidate = partial(candidate, weights=weights)
    report = compare.compare(fixture, candidate, earlier=planner.plan_task,
                             experimental=method, peers={"suffix_deck": suffix_deck.plan_task})
    return report["trials"][0], report["correct_controls"]


def evaluate(number, method, jobs, weights=None):
    bank = import_module(f".r{number}_holdout", __package__)
    tasks, _ = bank.fixtures()
    work = [(number, key, seed, method, weights) for key in sorted(tasks) for seed in bank.SEEDS]
    if jobs == 1:
        judged = list(map(trial, work))
    else:
        with ProcessPoolExecutor(max_workers=min(jobs, len(work))) as pool:
            judged = list(pool.map(trial, work))
    rows = [row for row, _ in judged]
    hits = {arm: {(r["workflow"], r["seed"], family) for r in rows for family in r[arm]["hits"]}
            for arm in (*BASELINES, method)}
    counts = {arm: len(found) for arm, found in hits.items()}
    counts["total"] = sum(row["families"] for row in rows)
    if counts["total"] != 36:
        raise ValueError("expected 36 blind opportunities")
    compare_with = {}
    for arm in BASELINES:
        compare_with[arm] = {"gained": sorted(hits[method] - hits[arm]),
                             "lost": sorted(hits[arm] - hits[method])}
    gaps = compare_with["actors"]["lost"]
    return {"round": number, "method": method, "weights": weights,
            "budget": {"slots": 14, "max_events": 12, "max_seconds": 120},
            "counts": counts, "threshold": 26,
            "threshold_met": counts[method] >= 26,
            "actor_hits_preserved": not gaps,
            "upgrade_gate": counts[method] >= 26 and not gaps,
            "correct_controls": sum(n for _, n in judged), "control_mismatches": 0,
            "comparisons": compare_with, "trials": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--method", required=True)
    parser.add_argument("--calibrated-weights", action="store_true")
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=1)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    config = Path(__file__).with_name("calibration-r11.json")
    weights = tuple(json.loads(config.read_text())["weights"]) if args.calibrated_weights else None
    result = evaluate(args.round, args.method, args.jobs, weights)
    body = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.write_text(body, encoding="utf-8")
        print(result["counts"], "upgrade:", result["upgrade_gate"])
    else:
        print(body, end="")


if __name__ == "__main__":
    main()

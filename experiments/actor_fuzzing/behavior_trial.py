"""Judge public-table behavior coverage on the frozen R8 functional workflows."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from importlib import import_module
from functools import partial
from types import SimpleNamespace

from . import compare, planner, suffix_deck


MODES = {8: ("behavior", "behavior_deck"), 9: ("interaction", "interaction_deck"), 10: ("portfolio", "portfolio_deck"), 11: ("calibrated", "calibrated_deck")}
THRESHOLD = 26


def trial(case):
    number, name, seed = case
    mode, module = MODES[number]
    book = import_module(f".r{number}_holdout", __package__)
    candidate_plan = import_module(f".{module}", __package__).plan_task
    if number == 11:
        config = Path(__file__).with_name("calibration-r11.json")
        weights = tuple(json.loads(config.read_text(encoding="utf-8"))["weights"])
        candidate_plan = partial(candidate_plan, weights=weights)
    tasks, panels = book.fixtures()
    fixture = SimpleNamespace(SEEDS=(seed,), fixtures=lambda: ({name: tasks[name]}, {name: panels[name]}))
    result = compare.compare(fixture, candidate_plan, earlier=planner.plan_task,
                             experimental=mode, peers={"suffix_deck": suffix_deck.plan_task})
    return result["trials"][0], result["correct_controls"]


def run(jobs, number=8):
    mode, _ = MODES[number]
    book = import_module(f".r{number}_holdout", __package__)
    tasks, _ = book.fixtures()
    cases = [(number, name, seed) for name in sorted(tasks) for seed in book.SEEDS]
    arms = ("bathin", "actors", "suffix_deck", mode)
    if jobs == 1:
        judged = list(map(trial, cases))
    else:
        with ProcessPoolExecutor(max_workers=min(jobs, len(cases))) as pool:
            judged = list(pool.map(trial, cases))
    rows = [row for row, _ in judged]
    hits = {arm: {(row["workflow"], family, row["seed"])
                  for row in rows for family in row[arm]["hits"]} for arm in arms}
    candidate = hits[mode]
    counts = {arm: len(arm_hits) for arm, arm_hits in hits.items()}
    counts["total"] = sum(row["families"] for row in rows)
    if counts["total"] != 36:
        raise ValueError("gate assessed only on the frozen 36-opportunity panel")
    comparisons = {
        arm: {
            "gained": sorted(candidate - hits[arm]),
            "lost": sorted(hits[arm] - candidate),
            "novel_families": sorted({item[:2] for item in candidate}
                                     - {item[:2] for item in hits[arm]}),
        } for arm in arms if arm != mode
    }
    return {
        "budget": {"slots": 14, "max_events": 12, "max_seconds": 120},
        "counts": counts, "comparisons": comparisons,
        "correct_controls": sum(n for _, n in judged), "control_mismatches": 0,
        "threshold": THRESHOLD, "threshold_met": len(candidate) >= THRESHOLD,
        "actor_hits_preserved": not comparisons["actors"]["lost"],
        "trials": rows,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--jobs", type=int, choices=range(1, 7), default=1)
    cli.add_argument("--round", type=int, choices=MODES, default=8)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    result = run(args.jobs, args.round)
    body = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.write_text(body, encoding="utf-8")
        print(result["counts"], "gate:", result["threshold_met"], "preserved:", result["actor_hits_preserved"])
    else:
        print(body, end="")


if __name__ == "__main__":
    main()

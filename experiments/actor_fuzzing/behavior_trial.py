"""Judge public-table behavior coverage on the frozen R8 functional workflows."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from types import SimpleNamespace

from . import behavior_deck, compare, planner, r8_holdout, suffix_deck


ARMS = ("bathin", "actors", "suffix_deck", "behavior")
THRESHOLD = 26


def trial(case):
    name, seed = case
    tasks, panels = r8_holdout.fixtures()
    fixture = SimpleNamespace(SEEDS=(seed,), fixtures=lambda: ({name: tasks[name]}, {name: panels[name]}))
    result = compare.compare(fixture, behavior_deck.plan_task, earlier=planner.plan_task,
                             experimental="behavior", peers={"suffix_deck": suffix_deck.plan_task})
    return result["trials"][0], result["correct_controls"]


def run(jobs):
    tasks, _ = r8_holdout.fixtures()
    cases = [(name, seed) for name in sorted(tasks) for seed in r8_holdout.SEEDS]
    if jobs == 1:
        judged = list(map(trial, cases))
    else:
        with ProcessPoolExecutor(max_workers=min(jobs, len(cases))) as pool:
            judged = list(pool.map(trial, cases))
    rows = [row for row, _ in judged]
    hits = {arm: {(row["workflow"], family, row["seed"])
                  for row in rows for family in row[arm]["hits"]} for arm in ARMS}
    candidate = hits["behavior"]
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
        } for arm in ARMS if arm != "behavior"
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
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    result = run(args.jobs)
    body = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.write_text(body, encoding="utf-8")
        print(result["counts"], "gate:", result["threshold_met"], "preserved:", result["actor_hits_preserved"])
    else:
        print(body, end="")


if __name__ == "__main__":
    main()

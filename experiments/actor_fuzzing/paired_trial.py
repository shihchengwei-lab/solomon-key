"""Frozen R12 trial: compare two selectors on exactly the same route pool."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

from . import calibrated_deck, compare, paired_deck, planner, r12_holdout, suffix_deck


ARMS = ("bathin", "actors", "suffix_deck", "greedy", "paired")


def count_pairs(masks, pairs, deck):
    covered = 0
    for word in deck:
        covered |= masks[word]
    return sum((covered & pair) == pair for pair in pairs)


def trial(item):
    key, seed = item
    home = Path(__file__).parent
    weights = tuple(json.loads((home / "calibration-r11.json").read_text(encoding="utf-8"))["weights"])
    tasks, cases = r12_holdout.fixtures()
    fixture = SimpleNamespace(SEEDS=(seed,), fixtures=lambda: ({key: tasks[key]}, {key: cases[key]}))
    built = {}

    def cached(task, case_seed):
        if not built:
            started = perf_counter()
            decks = [compare.submit(fn, task, case_seed) for fn in
                     (planner.plan_task, suffix_deck.plan_task)]
            built.update(decks=decks, seconds=perf_counter() - started)
        return built["decks"]

    def select(name, task, case_seed):
        decks = cached(task, case_seed)
        started = perf_counter()
        prepared = calibrated_deck.prepare(task, decks)
        if name == "greedy":
            result = calibrated_deck.pick(prepared, weights)
        else:
            result = paired_deck.pick(task, decks, weights)
        if built["seconds"] + perf_counter() - started > 120:
            raise ValueError(f"{key}/{seed}/{name}: total planning budget exceeded")
        if not set(result) <= prepared[0].keys():
            raise ValueError(f"{key}/{seed}/{name}: selection outside the shared route pool")
        built.update(prepared=prepared, task=task)
        return result

    scored = compare.compare(
        fixture, lambda t, s: select("paired", t, s), experimental="paired",
        earlier=lambda t, s: cached(t, s)[0],
        peers={"suffix_deck": lambda t, s: cached(t, s)[1],
               "greedy": lambda t, s: select("greedy", t, s)},
    )
    row = scored["trials"][0]
    masks, pairs = paired_deck.obligations(built["task"], built["prepared"][0])
    row["shared_pool"] = len(masks)
    row["complete_public_pairs"] = {
        "available": len(pairs), **{a: count_pairs(masks, pairs, row[a]["deck"]) for a in ("greedy","paired")}
    }
    return row, scored["correct_controls"]


def run(jobs):
    tasks, _ = r12_holdout.fixtures()
    items = [(key, seed) for key in sorted(tasks) for seed in r12_holdout.SEEDS]
    if jobs == 1:
        judged = list(map(trial, items))
    else:
        with ProcessPoolExecutor(max_workers=min(jobs, len(items))) as pool:
            judged = list(pool.map(trial, items))
    rows = [r for r, _ in judged]
    hits = {arm: {(r["workflow"], r["seed"], f) for r in rows for f in r[arm]["hits"]} for arm in ARMS}
    counts = {arm: len(arm_hits) for arm, arm_hits in hits.items()}
    counts["total"] = sum(row["families"] for row in rows)
    if counts["total"] != 36:
        raise ValueError("expected 36 fault-family × seed opportunities")
    return {
        "budget": {"slots": 14, "max_events": 12, "max_seconds": 120},
        "counts": counts, "threshold": 26, "threshold_met": counts["paired"] >= 26,
        "actor_hits_preserved": not (hits["actors"] - hits["paired"]),
        "correct_controls": sum(n for _, n in judged), "control_mismatches": 0,
        "comparisons": {arm: {"gained": sorted(hits["paired"] - hits[arm]),
                              "lost": sorted(hits[arm] - hits["paired"])} for arm in ARMS if arm != "paired"},
        "complete_public_pairs": {name: sum(row["complete_public_pairs"][name] for row in rows)
                                  for name in ("available", "greedy", "paired")},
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
        print(result["counts"], result["complete_public_pairs"], "preserved:", result["actor_hits_preserved"])
    else:
        print(body, end="")


if __name__ == "__main__":
    main()

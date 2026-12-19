"""Compare a frozen Bathin deck with a four-slot Furcas challenger."""
from __future__ import annotations

import argparse
import json
from importlib import import_module
from pathlib import Path
from time import perf_counter

from goetia.bathin import plan_task as bathin
from experiments.furcas import plan_task as furcas
from experiments.furcas_trial.fixtures import fixtures, score

SEEDS = (389, 457, 509)
SLOTS = 14
MAX_STEPS = 12
MAX_REPLACEMENTS = 4
SECONDS = 120
BASELINE = "30b60b78f5da2549c506456007a50803cb6de85b"


def observe(task, trace):
    model = task["model"]
    state = model["start"]
    values = []
    for event in trace:
        state = model["edges"][state][event]
        values.append(model["observe"][state])
    return values


def submit(planner, task, seed):
    start = perf_counter()
    deck = list(planner(task, seed))
    elapsed = perf_counter() - start
    if elapsed > SECONDS:
        raise ValueError(f"planner exceeded {SECONDS} seconds")
    if len(deck) != SLOTS or any(
        not 0 < len(trace) <= MAX_STEPS or not set(trace) <= set(task["alphabet"])
        for trace in deck
    ):
        raise ValueError("invalid test budget or event")
    return deck


def extract_panels(banks):
    tasks, panels = banks
    for name, rows in panels.items():
        task = tasks[name]
        def padded(model):
            # Bathin reserves "." for padding. It is an identity on every arm.
            return {
                "alphabet": "." + task["alphabet"],
                "model": {**model, "edges": {
                    state: {**edges, ".": state} for state, edges in model["edges"].items()
                }},
            }
        def task_with_model(row):
            return padded(row["model"])
        control, = (task_with_model(row) for row in rows if row["family"] is None)
        mutants = {row["family"]: task_with_model(row) for row in rows if row["family"] is not None}
        if len(mutants) != len(rows) - 1:
            raise ValueError("fixtures must contain one variant per family")
        yield name, (padded(task["model"]), control, mutants)


def traverse(task, deck):
    model = task["model"]
    for seq in deck:
        state = model["start"]
        for event in seq:
            if event != ".":
                yield state, event
            state = model["edges"][state][event]


def run(fixtures_module=None):
    if fixtures_module:
        module = import_module(fixtures_module)
        fixture_banks = module.fixtures()
        seeds = module.SEEDS
        score_check = module.score
    else:
        fixture_banks, seeds, score_check = fixtures(), SEEDS, score
    panels = extract_panels(fixture_banks)
    rows, found_main, found_furcas = [], set(), set()
    false_controls = 0
    for name, (task, control, mutants) in sorted(panels):
        for seed in seeds:
            a = submit(lambda task, seed: bathin(task, seed, engine="python"), task, seed)
            b = submit(furcas, task, seed)
            replaced = sum(left != right for left, right in zip(a, b))
            if replaced > MAX_REPLACEMENTS:
                raise ValueError("challenger replaced more than four slots")
            row = {"task": name, "seed": seed, "total_families": len(mutants), "replaced": replaced}
            if fixtures_module:
                covered = set(traverse(task, a))
                covered_after = set(traverse(task, b))
                missing = covered - covered_after
                if missing:
                    raise ValueError(f"{name}/{seed}: challenger dropped {len(missing)} baseline transitions")
                row["baseline_transitions"] = len(covered)
                row["added_transitions"] = len(covered_after - covered)
            for side, deck, hits in (("bathin", a, found_main), ("furcas", b, found_furcas)):
                reference = [observe(task, seq) for seq in deck]
                mismatch = any(observe(control, seq) != expected for seq, expected in zip(deck, reference))
                false_controls += mismatch
                found = sorted(family for family, variant in mutants.items() if any(
                    observe(variant, seq) != expected for seq, expected in zip(deck, reference)
                ))
                original = score_check(name, [seq.replace(".", "") for seq in deck], fixture_banks)
                if original["families"] != found or bool(original["false_controls"]) != mismatch:
                    raise ValueError("padding adapter changed the independent score")
                hits.update((name, family, seed) for family in found)
                row[side] = {"hits": found, "deck": deck, "false_control": mismatch}
            rows.append(row)
    new_families = sorted({hit[:2] for hit in found_furcas} - {hit[:2] for hit in found_main})
    lost = sorted(found_main - found_furcas)
    return {
        "baseline": BASELINE,
        "engine": "bathin-v1-python",
        "budget": {"slots": SLOTS, "steps": MAX_STEPS, "seconds": SECONDS},
        "seeds": list(seeds),
        "trials": rows,
        "counts": {"bathin": len(found_main), "furcas": len(found_furcas),
                   "total": sum(row["total_families"] for row in rows)},
        "new_families": new_families, "lost": lost,
        "new_hits": sorted(found_furcas - found_main), "false_controls": false_controls,
        "promotion": bool(new_families and not lost and not false_controls),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--fixtures-module", help="Independent fixture module for round two")
    args = parser.parse_args()
    result = json.dumps(run(args.fixtures_module), indent=2, ensure_ascii=False) + "\n"
    if args.out is None:
        print(result, end="")
    else:
        args.out.write_text(result, encoding="utf-8")
        obj = json.loads(result)
        print({key: obj[key] for key in ("counts", "new_families", "lost", "false_controls", "promotion")})


if __name__ == "__main__":
    main()

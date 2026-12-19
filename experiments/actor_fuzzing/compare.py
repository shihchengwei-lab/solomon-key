"""Reproducible comparisons. Planners receive only one public task, not variants."""

import argparse
from copy import deepcopy
from importlib import import_module
import json
from pathlib import Path
from time import perf_counter

from goetia import bathin


def pad(model):
    # Identity padding is separate from real actor operations.
    return {**model, "edges": {
        state: {**row, ".": state} for state, row in model["edges"].items()
    }}


def observe(model, trace):
    state = model["start"]
    shown = []
    for event in trace:
        state = model["edges"][state][event]
        shown.append(model["observe"][state])
    return shown


def submit(planner, task, seed):
    start = perf_counter()
    deck = planner(deepcopy(task), seed)
    if perf_counter() - start > 120:
        raise ValueError("planner exceeded the 120-second limit")
    if len(deck) != 14 or any(
        not isinstance(trace, str) or not 0 < len(trace) <= 12
        or not set(trace) <= set(task["alphabet"]) for trace in deck
    ):
        raise ValueError("expected 14 nonempty traces with at most 12 public events each")
    return deck


def witness():
    from . import reading_room as room

    tasks, panels = room.fixtures()
    ref = tasks["reading-room"]["model"]
    mutant = next(row["model"] for row in panels["reading-room"]
                  if row["family"] == room.OWNERSHIP_FAULT)
    good = [json.loads(x) for x in observe(ref, room.WITNESS)]
    bad = [json.loads(x) for x in observe(mutant, room.WITNESS)]
    count = lambda data: [sum(bool(seat) for seat in step) for step in data]
    assert good != bad and count(good) == count(bad)
    return {"events": room.WITNESS, "reference": good, "wrong": bad, "counts": count(good)}


def edges_seen(model, deck):
    seen = set()
    for trace in deck:
        state = model["start"]
        for event in trace:
            if event != ".":
                seen.add((state, event))
            state = model["edges"][state][event]
    return seen


def compare(module, challenger, action_metadata=None, earlier=None, *, frame_trial=False, suffix_trial=False, suffix_edge_trial=False, suffix_deck_trial=False, suffix_hybrid_trial=False,
            experimental=None, peers=None):
    tasks, panels = module.fixtures()
    if action_metadata is not None and set(action_metadata) != set(tasks):
        raise ValueError("action metadata must match the published workflows")
    rows, all_hits = [], {"bathin": set(), "actors": set()}
    peers = peers or {}
    rebuild = suffix_deck_trial or suffix_hybrid_trial or experimental is not None
    diagnostic_trial = frame_trial or suffix_trial or suffix_edge_trial or rebuild
    latest = "suffix_hybrid" if suffix_hybrid_trial else "suffix_deck" if suffix_deck_trial else "suffix_edge" if suffix_edge_trial else "suffix" if suffix_trial else "frame" if frame_trial else "lineage" if earlier else "actors"
    latest = experimental or latest
    if peers and (not rebuild or earlier is None or set(peers) & {"bathin", "actors", latest}):
        raise ValueError("peer arms require distinct names and a rebuild trial with the actor baseline")
    if earlier is not None:
        all_hits[latest] = set()
    all_hits.update({name: set() for name in peers})
    for key, original in sorted(tasks.items()):
        chars = original["alphabet"]
        task = {**original, "alphabet": chars if "." in chars else "." + chars,
                "model": pad(original["model"])}
        if action_metadata is not None:
            if set(action_metadata[key]) != set(task["actors"]):
                raise ValueError(f"{key}: action metadata does not match actor events")
            task["actions"] = action_metadata[key]
        variants = [(row["family"], pad(row["model"])) for row in panels[key]]
        for seed in module.SEEDS:
            # Both arms see identical identity-aware reference states & observations.
            # Only the challenger uses the actor/action metadata to choose traces.
            baseline = {k: task[k] for k in ("alphabet", "model")}
            a = submit(lambda t, s: bathin.plan_task(t, s, engine="python"), baseline, seed)
            b = submit(challenger, task, seed)
            decks = {"bathin": a, latest: b}
            if earlier is not None:
                decks["actors"] = submit(earlier, task, seed)
            decks.update({name: submit(p, task, seed) for name, p in peers.items()})
            old_edges = edges_seen(task["model"], a)
            replacements, retained = {}, {}
            for arm, deck in decks.items():
                incumbent = decks["actors"] if diagnostic_trial and (arm == latest or arm in peers) else a
                required = edges_seen(task["model"], incumbent) if incumbent is not a else old_edges
                replacements[arm] = sum(left != right for left, right in zip(incumbent, deck))
                walked = edges_seen(task["model"], deck)
                retained[arm] = {"required": len(required), "retained": len(required & walked)}
                if rebuild and (arm == latest or arm in peers):
                    continue
                if replacements[arm] > 4:
                    raise ValueError(f"{key}/{seed}/{arm}: replaced more than four routes")
                if required - walked:
                    raise ValueError(f"{key}/{seed}/{arm}: dropped reference transitions")
            row = {"workflow": key, "seed": seed, "replaced": replacements[latest],
                   "families": len({family for family, _ in variants if family is not None})}
            if earlier is not None:
                row["replacements_by_arm"] = replacements
            if rebuild:
                row["reference_edges_by_arm"] = retained
            for arm, deck in decks.items():
                expected = [observe(task["model"], trace) for trace in deck]
                hits = [family for family, variant in variants if any(
                    observe(variant, trace) != target for trace, target in zip(deck, expected)
                )]
                if None in hits:
                    raise ValueError(f"incorrect control verdict: {key}/{seed}/{arm}")
                families = sorted(set(hits))
                all_hits[arm].update((key, family, seed) for family in families)
                row[arm] = {"deck": deck, "hits": families, "false_control": False}
                if diagnostic_trial:
                    first = {}
                    for family, variant in variants:
                        if family is None or family not in families:
                            continue
                        for trace, target in zip(deck, expected):
                            actual = observe(variant, trace)
                            for step, (want, got) in enumerate(zip(target, actual), 1):
                                if want != got:
                                    hit = {"trace": trace[:step], "step": step, "expected": want, "actual": got}
                                    previous = first.get(family)
                                    if previous is None or (step, hit["trace"]) < (previous["step"], previous["trace"]):
                                        first[family] = hit
                                    break
                    row[arm]["first_divergence"] = first
            rows.append(row)
    a, b = all_hits["bathin"], all_hits[latest]
    result = {
        "engine": "bathin-python",
        "budget": {"slots": 14, "max_events": 12, "max_seconds": 120},
        "trials": rows,
        "counts": {**{arm: len(hits) for arm, hits in all_hits.items()},
                   "total": sum(row["families"] for row in rows)},
        "gained": sorted(b - a), "lost": sorted(a - b),
        "novel_families": sorted({x[:2] for x in b} - {x[:2] for x in a}),
        "control_mismatches": 0,
    }
    if earlier is not None:
        actor_hits = all_hits["actors"]
        result["vs_previous"] = {"gained": sorted(b - actor_hits), "lost": sorted(actor_hits - b)}
    if diagnostic_trial:
        result["vs_previous"]["novel_families"] = sorted({x[:2] for x in b} - {x[:2] for x in actor_hits})
        result["correct_controls"] = sum(
            sum(panel["family"] is None for panel in panels[row["workflow"]]) * len(all_hits)
            for row in rows
        )
        result["replacement_reference"] = {"bathin": "bathin", "actors": "bathin", latest: "actors", **{name: "actors" for name in peers}}
    if rebuild:
        result["free_rebuild"] = True
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fixtures", default="experiments.actor_fuzzing.reading_room")
    cli.add_argument("--witness", action="store_true", help="show the fixed same-count seat counterexample")
    cli.add_argument("--actions", type=Path, help="read separately frozen action labels")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--suffix-hybrid", action="store_true", help="compare a hybrid suffix deck that protects some actor routes")
    mode.add_argument("--suffix-deck", action="store_true", help="compare a freshly constructed suffix deck at the same route budget")
    mode.add_argument("--suffix-edge", action="store_true", help="compare the transition-specific suffix planner")
    mode.add_argument("--suffix", action="store_true", help="compare the distinguishing-suffix planner with Bathin and the actor-only incumbent")
    mode.add_argument("--frame", action="store_true", help="compare the cross-object planner with Bathin and the actor-only incumbent")
    mode.add_argument("--lineage", action="store_true", help="compare the lineage planner with both previous arms")
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.witness:
        result = witness()
    else:
        from .planner import plan_task
        metadata = json.loads(args.actions.read_text(encoding="utf-8")) if args.actions else None
        fixtures = import_module(args.fixtures)
        if args.suffix_hybrid:
            from .suffix_hybrid import plan_task as suffix_hybrid_plan
            result = compare(fixtures, suffix_hybrid_plan, metadata, earlier=plan_task, suffix_hybrid_trial=True)
        elif args.suffix_deck:
            from .suffix_deck import plan_task as suffix_deck_plan
            result = compare(fixtures, suffix_deck_plan, metadata, earlier=plan_task, suffix_deck_trial=True)
        elif args.suffix_edge:
            from .suffix_edge import plan_task as suffix_edge_plan
            result = compare(fixtures, suffix_edge_plan, metadata, earlier=plan_task, suffix_edge_trial=True)
        elif args.suffix:
            from .suffix import plan_task as suffix_plan
            result = compare(fixtures, suffix_plan, metadata, earlier=plan_task, suffix_trial=True)
        elif args.frame:
            from .frame import plan_task as frame_plan
            result = compare(fixtures, frame_plan, metadata, earlier=plan_task, frame_trial=True)
        elif args.lineage:
            from .lineage import plan_task as lineage_plan
            result = compare(fixtures, lineage_plan, metadata, earlier=plan_task)
        else:
            result = compare(fixtures, plan_task, metadata)
    body = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.write_text(body, encoding="utf-8")
        print(result.get("counts", result))
    else:
        print(body, end="")


if __name__ == "__main__":
    main()

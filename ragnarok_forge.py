"""Ragnarok Forge: evaluate an improvement method on two fresh tasks."""
import argparse
from collections import deque
import itertools
import json
from pathlib import Path

from experiments.forge_tasks import Fault, TASKS
from goetia.hunters.vassago_v2 import generate_inputs

ROUNDS = 3
TRIALS = 24  # trials per round / per arm, not a wall-clock time claim
SLOTS = 8
WIDTH = 8
SEED = 0


def initial_deck(task):
    schema = {"fields": {"t": {"type": "list", "min_size": WIDTH, "max_size": WIDTH,
                               "of": {"type": "str", "alphabet": task.actions,
                                      "min_size": 1, "max_size": 1}}}}
    return tuple("".join(row["t"]) for row in generate_inputs(schema, SLOTS, SEED))


def one_step(task, fault, state, previous, action):
    edge = (state, action)
    if fault is not None and edge == fault.edge and (fault.previous is None or fault.previous == previous):
        return fault.target
    return task.step(state, action)


def score(task, deck, faults):
    # Do not short circuit after finding a mismatch: one evaluation has
    # exactly len(faults) * SLOTS * WIDTH event pairs in either arm.
    hit = set()
    for fault in faults:
        for trace in deck:
            reference = candidate = task.initial
            previous = None
            for action in trace:
                next_ref = task.step(reference, action)
                next_cand = one_step(task, fault, candidate, previous, action)
                if next_ref != next_cand:
                    hit.add(fault.key)
                previous = (candidate, action)
                reference, candidate = next_ref, next_cand
    return hit


def edges(task, deck):
    out = set()
    for trace in deck:
        state = task.initial
        for action in trace:
            if action != "N":
                out.add((state, action))
            state = task.step(state, action)
    return out


def shortest_training_witness(task, fault):
    if fault.previous is not None:
        raise ValueError("訓練只接受一步錯版")
    queue = deque([(task.initial, "")])
    seen = {task.initial}
    while queue:
        state, prefix = queue.popleft()
        if len(prefix) == WIDTH:
            continue
        for action in task.actions:
            path = prefix + action
            successor = task.step(state, action)
            if (state, action) == fault.edge and fault.target != successor:
                return path
            if successor not in seen:
                seen.add(successor)
                queue.append((successor, path))
    raise ValueError("訓練錯版沒有可到達的反例")


def training(task):
    return tuple(Fault(edge, target, "training") for edge in task.training_edges
                 for target in task.states if target != task.step(*edge))


def candidate_decks(task, deck, known, witnesses):
    prefixes = {trace for key, trace in witnesses.items() if key not in known}
    variants = set(prefixes)
    for prefix in prefixes:
        if len(prefix) < WIDTH:
            variants.update(prefix + a for a in task.actions if a != "N")
    traces = sorted({p.ljust(WIDTH, "N") for p in variants} - set(deck))
    decks = (deck[:i] + (t,) + deck[i + 1:] for i, t in itertools.product(range(SLOTS), traces))
    # Run the exact same number of checks even if one side stalls or exhausts its proposals.
    return itertools.islice(itertools.chain(decks, itertools.repeat(deck)), TRIALS)


def evolve(task, deck, protected, faults, witnesses, *, planner=None):
    known = score(task, deck, faults)
    used = 1
    history = []
    for index in range(ROUNDS):
        coverage_before = edges(task, deck)
        best, best_hits = deck, known
        vetoed = 0
        propose = candidate_decks if planner is None else planner
        for proposal in propose(task, deck, known, witnesses):
            candidate_hits = score(task, proposal, faults)
            used += 1
            # Compute coverage in both arms so the budget counts the same
            # operations; only the challenger may turn it into a veto.
            kept = coverage_before <= edges(task, proposal)
            if known <= candidate_hits and len(candidate_hits) > len(best_hits):
                if protected and not kept:
                    vetoed += 1
                else:
                    best, best_hits = proposal, candidate_hits
        history.append({"round": index + 1, "changed": best != deck,
                        "training_hits": len(best_hits), "coverage_vetoes": vetoed})
        deck, known = best, best_hits
    return deck, {"rounds": history, "deck_evaluations": used, "training_faults": len(faults),
                  "event_pairs_checked": used * len(faults) * SLOTS * WIDTH}


def _load_holdout(task):
    from experiments.forge_final import holdout
    return tuple(holdout(task))


def decision(regressions, incumbent_mechanisms, challenger_mechanisms):
    novel = challenger_mechanisms - incumbent_mechanisms
    return not any(regressions.values()) and bool(novel), sorted(novel)


def comparison(tasks=TASKS, load_holdout=_load_holdout):
    tasks = tuple(tasks)
    if len(tasks) != 2 or len({task.name for task in tasks}) != 2:
        raise ValueError("Forge 必須使用兩個獨立命名的任務")
    frozen = {}
    for task in tasks:
        start = initial_deck(task)
        faults = training(task)
        # Shared one-time oracle work comes from the same training material,
        # not from a separate search allotment for either arm.
        witnesses = {fault.key: shortest_training_witness(task, fault) for fault in faults}
        arms = {name: evolve(task, start, guard, faults, witnesses)
                for name, guard in (("incumbent", False), ("challenger", True))}
        if arms["incumbent"][1]["event_pairs_checked"] != arms["challenger"][1]["event_pairs_checked"]:
            raise ValueError("兩邊試算預算不等")
        frozen[task.name] = arms

    regressions, incumbent_mechanisms, challenger_mechanisms = {}, set(), set()
    results = {}
    for task in tasks:
        # First access only after *all four* runs have frozen their descendants.
        faults = tuple(load_holdout(task))
        if (not faults or len({x.key for x in faults}) != len(faults)
                or any((f.previous is None and f.edge in task.training_edges)
                       or f.target == task.step(*f.edge) for f in faults)):
            raise ValueError("保留題無效或混入訓練錯版")
        checks = {}
        hitsets = {}
        for name, (deck, trace) in frozen[task.name].items():
            hitsets[name] = observed = score(task, deck, faults)
            families = {f.family for f in faults if f.key in observed}
            (incumbent_mechanisms if name == "incumbent" else challenger_mechanisms).update(families)
            checks[name] = {**trace, "deck": deck, "caught": len(observed), "mechanisms": sorted(families)}
        missing = hitsets["incumbent"] - hitsets["challenger"]
        regressions[task.name] = sorted(missing)
        results[task.name] = {"holdout": len(faults), "arms": checks, "lost": sorted(missing),
                              "added": sorted(hitsets["challenger"] - hitsets["incumbent"])}
    promoted, novel = decision(regressions, incumbent_mechanisms, challenger_mechanisms)
    return {"format": "ragnarok-forge-1", "rounds_per_task": ROUNDS, "decks_per_round": TRIALS,
            "traces_per_deck": SLOTS, "events_per_trace": WIDTH, "tasks": results,
            "new_fault_mechanisms": novel, "promoted": promoted,
            "selected": "coverage-guard" if promoted else "incumbent"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = json.dumps(comparison(), indent=2, ensure_ascii=False)
    if args.out:
        with args.out.open("x", encoding="utf-8") as f:
            f.write(report + "\n")
    print(report)


if __name__ == "__main__":
    main()

"""Finite meta-search: diagnosis changes the proposal method, never the final judge."""
import argparse
from dataclasses import asdict, dataclass, replace
from collections import deque
import itertools
import json
from pathlib import Path

import ragnarok_forge as forge
from experiments.forge_final import holdout

META_LIMIT = 6
PLAN_LIMIT = 2048


@dataclass(frozen=True)
class Method:
    arity: int = 1
    prefilter: bool = False
    splice: bool = False
    suffix: int = 1


def planner(method, counts, *, offset=0):
    """Pair slots atomically; keep reference-transition coverage, not known final cases."""
    def plan(task, deck, known, witnesses):
        wanted = {path for key, path in witnesses.items() if key not in known}
        bank = set(wanted)
        for prefix in list(wanted):
            for n in range(1, method.suffix + 1):
                if len(prefix) + n <= forge.WIDTH:
                    bank.update(prefix + "".join(steps) for steps in itertools.product(
                        task.actions.replace("N", ""), repeat=n))
        if method.splice:
            seeds = [t.rstrip("N") for t in deck] + sorted(wanted)
            bank.update(a + b for a, b in itertools.product(seeds, repeat=2)
                        if a and b and len(a + b) <= forge.WIDTH)
        bank = sorted({t.ljust(forge.WIDTH, "N") for t in bank} - set(deck))
        baseline = forge.edges(task, deck)
        old = [forge.edges(task, (trace,)) for trace in deck]
        masks = {trace: forge.edges(task, (trace,)) for trace in bank}
        bank.sort(key=lambda trace: (-len(masks[trace] - baseline), trace))
        # Sampling the first trace of one slot exhaustively starved other
        # slots in Forge v1. Try distinct slots before the next trace.
        singles = (((i, trace),) for trace in bank for i in range(forge.SLOTS))
        slots = tuple(itertools.combinations(range(forge.SLOTS), 2))
        pairs = (((i, a), (j, b)) for a, b in itertools.permutations(bank[:12], 2) for i, j in slots)
        eligible = []
        for edits in itertools.islice(itertools.chain(singles, pairs if method.arity == 2 else ()), PLAN_LIMIT):
            counts["planned"] += 1
            indices = {idx for idx, _ in edits}
            coverage = set().union(*(e for i, e in enumerate(old) if i not in indices),
                                   *(masks[trace] for _, trace in edits))
            if method.prefilter and not baseline <= coverage:
                counts["blocked_in_planner"] += 1
                continue
            candidate = list(deck)
            for idx, trace in edits:
                candidate[idx] = trace
            candidate = tuple(candidate)
            obvious = sum(p in candidate for p in (w.ljust(forge.WIDTH, "N") for w in wanted))
            eligible.append((len(edits), obvious, len(coverage - baseline), candidate))
        ranked = sorted(eligible, key=lambda x: (-x[1], -x[2], x[0], x[3]))
        unique = tuple(dict.fromkeys(row[3] for row in ranked))
        start = offset % len(unique) if unique else 0
        ordered = unique[start:] + unique[:start]
        return itertools.islice(itertools.chain(ordered, itertools.repeat(deck)), forge.TRIALS)

    return plan


def run_method(task, method, protected):
    faults = forge.training(task)
    witnesses = {fault.key: forge.shortest_training_witness(task, fault) for fault in faults}
    counters = {"planned": 0, "blocked_in_planner": 0}
    # The root challenger is exactly the original strict, single-slot method.
    custom = None if method == Method() else planner(method, counters)
    deck, trace = forge.evolve(task, forge.initial_deck(task), protected, faults, witnesses, planner=custom)
    return deck, {**trace, **counters}


def derive(method, diagnostic):
    """Turn observed failure modes into new methods, including failed lineages."""
    if diagnostic["coverage_blocks"] or diagnostic["stalled"]:
        if not method.prefilter:
            yield "coverage-veto: spend measured trials only after checking coverage", replace(method, prefilter=True)
        if method.arity == 1:
            yield "one-slot stall: try atomic two-slot replacements", replace(method, arity=2, prefilter=True)
    if diagnostic["stalled"] or diagnostic["development_misses"]:
        if not method.splice:
            yield "thin trace pool: splice valid test prefixes", replace(method, splice=True)
        if method.suffix == 1:
            yield "local search stalled: admit two-action suffixes", replace(method, suffix=2)


def development(method):
    per_task, detected = {}, set()
    families = set()
    coverage_blocks = stalled = trainings = total = 0
    for task in forge.TASKS:
        deck, trace = run_method(task, method, True)
        # Forge v1 tests have already been opened. They are development
        # evidence now and never determine the final promotion.
        known = tuple(holdout(task))
        score = forge.score(task, deck, known)
        total += len(known)
        families.update(f.family for f in known if f.key in score)
        detected.update((task.name, key) for key in score)
        coverage_blocks += trace["blocked_in_planner"] + sum(r["coverage_vetoes"] for r in trace["rounds"])
        stalled += int(not any(r["changed"] for r in trace["rounds"]))
        trainings += trace["rounds"][-1]["training_hits"]
        per_task[task.name] = {"known_hits": len(score), **trace}
    return {"coverage_blocks": coverage_blocks, "stalled": stalled,
            "development_misses": total - len(detected), "families": sorted(families),
            "known_hits": len(detected), "training_hits": trainings, "tasks": per_task}


def meta_search(evaluate=development, limit=META_LIMIT):
    if not 1 <= limit <= META_LIMIT:
        raise ValueError("外層預算不在範圍內")
    root = Method()
    agenda = deque([("replay the rejected coverage guard", None, root)])
    seen = {root}
    history = []
    best = None
    for _ in range(limit):
        if not agenda:
            break
        reason, parent, method = agenda.popleft()
        diag = evaluate(method)
        # Development-only ranking. The final winner uses Forge's frozen,
        # strictly stronger no-regression criterion below.
        rank = (len(diag["families"]), diag["known_hits"], diag["training_hits"])
        if best is None or rank > best[0]:
            best = rank, method
        history.append({"method": asdict(method), "parent": None if parent is None else asdict(parent),
                        "why": reason, "diagnostic": diag})
        for why, new in derive(method, diag):
            if new not in seen:
                agenda.append((why, method, new))
                seen.add(new)
    return best[1], history, "meta-budget" if agenda else "no-new-method"


def _fresh_tasks():
    from experiments.meta_tasks import FRESH
    return FRESH


def final_ragnarok(selected, load_tasks=_fresh_tasks, load_holdout=holdout):
    frozen = {}
    tasks = tuple(load_tasks())
    names = {t.name for t in tasks}
    if len(tasks) != 2 or len(names) != 2 or names & {t.name for t in forge.TASKS}:
        raise ValueError("需要兩個新任務")
    for task in tasks:
        frozen[task.name] = {"incumbent": run_method(task, Method(), False),
                             "challenger": run_method(task, selected, True)}
    lost, families_a, families_b, scores = {}, set(), set(), {}
    for task in tasks:
        final = tuple(load_holdout(task))
        trained = {f.key for f in forge.training(task)}
        if (not final or len({f.key for f in final}) != len(final)
                or trained & {f.key for f in final}
                or any(f.target == task.step(*f.edge) for f in final)):
            raise ValueError("保留題不完整、沒有差異，或和訓練重疊")
        a, b = (forge.score(task, frozen[task.name][key][0], final)
                for key in ("incumbent", "challenger"))
        families_a.update(f.family for f in final if f.key in a)
        families_b.update(f.family for f in final if f.key in b)
        lost[task.name] = sorted(a - b)
        trace_a, trace_b = (frozen[task.name][key][1] for key in ("incumbent", "challenger"))
        if trace_a["event_pairs_checked"] != trace_b["event_pairs_checked"]:
            raise ValueError("兩邊評分試算預算不同")
        scores[task.name] = {"total": len(final), "incumbent": len(a), "challenger": len(b),
                             "lost": lost[task.name], "added": sorted(b - a),
                             "arena_budget": trace_a["event_pairs_checked"],
                             "incumbent_trace": trace_a, "challenger_trace": trace_b}
    promoted, novel = forge.decision(lost, families_a, families_b)
    return {"scores": scores, "promoted": promoted, "new_mechanisms": novel,
            "selected": "challenger" if promoted else "incumbent"}


def campaign():
    method, rounds, stop = meta_search()
    return {"format": "ragnarok-meta-1", "meta_rounds": rounds, "stop": stop,
            "outer_method_limit": META_LIMIT, "planner_checks_per_round_limit": PLAN_LIMIT,
            "frozen_challenger": asdict(method), "ragnarok": final_ragnarok(method)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = json.dumps(campaign(), ensure_ascii=False, indent=2)
    if args.out:
        with args.out.open("x", encoding="utf-8") as f:
            f.write(result + "\n")
    print(result)


if __name__ == "__main__":
    main()

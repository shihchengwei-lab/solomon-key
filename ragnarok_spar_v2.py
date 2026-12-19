"""Coverage guard ablation: same arena, then reserved history-sensitive faults."""
import argparse
import json
from pathlib import Path

import ragnarok_spar as arena
from experiments.lending_rules import EVENTS, STATES


def _fresh():
    from experiments.lending_history_final import final_faults
    return tuple(final_faults())


def _prior():
    from experiments.lending_final import final_mutants
    return tuple(final_mutants())


def compare(*, limit=arena.MAX_ROUNDS, fresh_loader=_fresh, previous_loader=_prior):
    starts = arena.start_decks()
    # Complete and freeze both training runs before opening either evaluation
    # suite. The previous match is a regression suite, not the new holdout.
    runs = {name: arena.prepare(limit=limit, starts=starts, protect_edges=guard)
            for name, guard in (("unguarded", False), ("guarded", True))}
    prior = previous_loader()
    fresh = fresh_loader()
    if not fresh or len({fault.name for fault in fresh}) != len(fresh):
        raise ValueError("新決戰題不存在或標籤重複")

    def fresh_hits(deck):
        return {fault.name for fault in fresh if any(fault.detects_on(trace) for trace in deck)}

    stats = {}
    for mode, (before, after, pool, rounds, stop) in runs.items():
        league = {}
        for seat, start, final in zip(("goetia", "einherjar"), before, after, strict=True):
            a, b = arena.covered_edges(start), arena.covered_edges(final)
            c, d = arena.hits(start, prior), arena.hits(final, prior)
            e, f = fresh_hits(start), fresh_hits(final)
            league[seat] = {
                "coverage": {"before": len(a), "after": len(b), "lost": sorted(a - b), "added": sorted(b - a)},
                "old_regression": {"before": len(c), "after": len(d), "total": len(prior), "lost": sorted(c - d)},
                "fresh_history": {"before": len(e), "after": len(f), "total": len(fresh),
                                  "lost": sorted(e - f), "added": sorted(f - e)},
                "training_hits": len(arena.hits(final, pool)), "final_deck": final,
                "promoted": a <= b and c <= d and e < f,
            }
        stats[mode] = {"rounds": rounds, "stop": stop, "teams": league}
    return {"format": "ragnarok-spar-guard-1", "traces_per_side": arena.SLOTS,
            "events_per_trace": arena.WIDTH, "possible_non_idle_edges": len(STATES) * (len(EVENTS) - 1),
            "new_faults_require_adjacent_context": True, "runs": stats}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, choices=range(1, arena.MAX_ROUNDS + 1), default=arena.MAX_ROUNDS)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    encoded = json.dumps(compare(limit=args.rounds), ensure_ascii=False, indent=2)
    if args.out:
        with args.out.open("x", encoding="utf-8") as f:
            f.write(encoded + "\n")
    print(encoded)


if __name__ == "__main__":
    main()

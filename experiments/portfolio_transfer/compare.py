"""Separate planner detections from the randomized checks that can hide misses."""
from collections import defaultdict
import json

from run import CASES, SEEDS, deck, evaluate, exact_status, inputs_ok
from guided import BUILDERS


def compare(seeds):
    counts = defaultdict(dict)
    losses = []
    for name, (c, impl, faults) in CASES.items():
        seeds = tuple(seeds)
        old = [deck(c, seed) for seed in seeds]
        new = [deck(c, seed, BUILDERS[name]) for seed in seeds]
        if name != "temporal":
            assert old == new
        assert all(exact_status(c, impl(), test) for routes in old + new for test in routes)
        for fault in faults:
            def hit_totals(rows):
                return [sum(not exact_status(c, impl(fault), test) for test in tests)
                        for tests in rows]
            before, after = hit_totals(old), hit_totals(new)
            losses.extend((name, fault, s) for s, a, b in zip(seeds, before, after) if a and not b)
            counts[name][fault] = {"v2": before, "guided": after}
    assert not losses, losses
    temporal = counts["temporal"]["position_without_identity"]
    assert temporal["guided"] != temporal["v2"], "checkpoint adapter had no effect"
    assert all(temporal["guided"]), temporal
    return {"seeds": seeds, "witnesses_per_seed": dict(counts), "losses": losses}


def main():
    out = {"direct": inputs_ok(),
           "planner_only": compare(SEEDS),
           "additional_seeds_same_models": compare(range(3, 12)),
           "random_and_planner": {"incumbent": evaluate(), "guided": evaluate(BUILDERS)}}
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

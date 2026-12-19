"""Post-blind analysis: separate route-pool misses from route-selection misses.

This deliberately reads the opened variants. Never use it to submit a deck.
"""
import json
from pathlib import Path

from . import calibrated_deck, compare, r11_holdout


def diagnose():
    home = Path(__file__).parent
    measured = json.loads((home / "calibrated-result.json").read_text(encoding="utf-8"))
    weights = tuple(json.loads((home / "calibration-r11.json").read_text(encoding="utf-8"))["weights"])
    tasks, panels = r11_holdout.fixtures()
    rows = []
    for row in measured["trials"]:
        key = row["workflow"]
        ref = compare.pad(tasks[key]["model"])
        baseline_decks = [row[arm]["deck"] for arm in ("actors", "suffix_deck")]
        pool = calibrated_deck.prepare(tasks[key], baseline_decks)
        selected = calibrated_deck.pick(pool, weights)
        if selected != row["calibrated"]["deck"]:
            raise ValueError(f"saved selected deck differs on {key}/{row['seed']}")
        variants = [(variant["family"], compare.pad(variant["model"])) for variant in panels[key]]
        witnesses = {}
        for word in pool[0]:
            expected = compare.observe(ref, word)
            for family, alt in variants:
                if family not in witnesses and compare.observe(alt, word) != expected:
                    if family is None:
                        raise ValueError(f"false positive in route pool for {key}")
                    witnesses[family] = word
        known = {family for family, _ in variants if family is not None}
        hits = set(row["calibrated"]["hits"])
        if not hits <= witnesses.keys():
            raise ValueError(f"selected hits absent from pool for {key}")
        rows.append({
            "workflow": key, "seed": row["seed"],
            "reachable": len(witnesses), "selected_hits": len(hits),
            "selection_misses": {f: witnesses[f] for f in sorted(witnesses.keys() - hits)},
            "pool_misses": sorted(known - witnesses.keys()),
        })
    return {
        "post_blind_only": True,
        "reachable": sum(row["reachable"] for row in rows),
        "selected_hits": sum(row["selected_hits"] for row in rows),
        "selection_misses": sum(len(row["selection_misses"]) for row in rows),
        "pool_misses": sum(len(row["pool_misses"]) for row in rows),
        "trials": rows,
    }


if __name__ == "__main__":
    print(json.dumps(diagnose(), ensure_ascii=False, indent=2))

"""Reproduce known functional counterexamples on opened toy panels only.

This diagnostic explicitly reads fault variants; it cannot submit a blind deck.
"""
from collections import deque
from itertools import combinations
import argparse
import json
from pathlib import Path

from . import compare, r26_holdout


def detects(ref, variant, word):
    good, bad = ref["start"], variant["start"]
    for event in word:
        good = ref["edges"][good][event]
        bad = variant["edges"][bad][event]
        if ref["observe"][good] != variant["observe"][bad]:
            return True
    return False


def compress(ref, variants, original):
    """Shortest nonempty deletion subsequence retaining the route's own hits."""
    known = {name for name, variant in variants.items() if detects(ref, variant, original)}
    seen = set()
    for size in range(1, len(original)):
        for keep in combinations(original, size):
            word = "".join(keep)
            if word in seen:
                continue
            seen.add(word)
            if all(detects(ref, variants[name], word) for name in known):
                return word, known
    return original, known


def extension(ref, bad, word, events, limit):
    good, wrong = ref["start"], bad["start"]
    for e in word:
        good = ref["edges"][good][e]
        wrong = bad["edges"][wrong][e]
        if ref["observe"][good] != bad["observe"][wrong]:
            return ""
    queue = deque([(good, wrong, "")])
    seen = {(good, wrong)}
    while queue:
        a, b, prefix = queue.popleft()
        if len(prefix) == limit:
            continue
        for e in events:
            na, nb = ref["edges"][a][e], bad["edges"][b][e]
            pair = (na, nb)
            if ref["observe"][na] != bad["observe"][nb]:
                return prefix + e
            if pair not in seen:
                seen.add(pair)
                queue.append((na, nb, prefix + e))
    return None


def evaluate():
    tasks, panels = r26_holdout.fixtures()
    source = json.loads(Path(__file__).with_name("invariant-result.json").read_text())
    rows = []
    for row in source["trials"]:
        key, seed = row["workflow"], row["seed"]
        task = tasks[key]
        ref, events = task["model"], task["alphabet"]
        variants = {v["family"]: v["model"] for v in panels[key] if v["family"] is not None}
        controls = [v["model"] for v in panels[key] if v["family"] is None]
        green = lambda deck: not any(detects(ref, control, word)
                                    for control in controls for word in deck)
        score = lambda deck: {f for f, v in variants.items() if any(detects(ref, v, w) for w in deck)}
        original = [w.replace(".", "") for w in row["actors"]["deck"]]
        core_and_hits = [compress(ref, variants, w) for w in original]
        compact = [w for w, _ in core_and_hits]
        old = score(original)
        if old != set(row["actors"]["hits"]):
            raise ValueError(f"{key}/{seed}: original no longer reproduces recorded hits")
        if not old <= score(compact) or not green(compact):
            raise ValueError(f"{key}/{seed}: compression changed verdict")
        final, caught = list(compact), score(compact)
        while missing := variants.keys() - caught:
            best = None
            for i, word in enumerate(final):
                for family in sorted(missing):
                    added = extension(ref, variants[family], word, events, 12 - len(word))
                    if not added:
                        continue
                    proposed = word + added
                    gains = {f for f in missing if detects(ref, variants[f], proposed)}
                    merit = (-len(gains), len(added), i, proposed)
                    if best is None or merit < best[0]:
                        best = merit, i, proposed, gains
            if best is None:
                break
            _, i, word, gain = best
            final[i] = word
            caught.update(gain)
        if len(final) != 14 or any(not (0 < len(w) <= 12) or not set(w) <= set(events) for w in final):
            raise ValueError("route budget violated")
        if not old <= score(final) or not green(final) or score(final) != caught:
            raise ValueError(f"{key}/{seed}: final replay changed verdict")
        rows.append({"workflow": key, "seed": seed,
                     "original_events": sum(map(len, original)),
                     "compressed_events": sum(map(len, compact)),
                     "expanded_events": sum(map(len, final)),
                     "pairs": [{"original": a, "compressed": b, "extended": c, "original_hits": sorted(h)}
                               for a, (b, h), c in zip(original, core_and_hits, final)],
                     "baseline_hits": sorted(old), "short_hits": sorted(score(compact)),
                     "extended_hits": sorted(caught), "gained": sorted(caught - old),
                     "lost": sorted(old - caught), "correct_controls": len(controls)})
    return {
        "opened_panel_only": True, "uses_fault_labels_to_choose_routes": True,
        "counts": {"baseline": sum(len(r["baseline_hits"]) for r in rows),
                   "compressed": sum(len(r["short_hits"]) for r in rows),
                   "extended": sum(len(r["extended_hits"]) for r in rows),
                   "total": 36},
        "events": {kind: sum(r[f"{kind}_events"] for r in rows)
                   for kind in ("original", "compressed", "expanded")},
        "lost": sum(len(r["lost"]) for r in rows),
        "trials": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = evaluate()
    body = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.write_text(body, encoding="utf-8")
        print(result["counts"], result["events"], "lost:", result["lost"])
    else:
        print(body, end="")


if __name__ == "__main__":
    main()

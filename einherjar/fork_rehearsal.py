"""Lossless paired endings under the existing fixed test-deck budget."""
from itertools import combinations

from einherjar.deep_rehearsal import catalog, new_policy, prepared
from einherjar.transfer import SLOTS, WIDTH, judge
from einherjar.fork_packer import pack_deck

PROFILES = (
    ("patch", 1, 0, False), ("patch", 2, 0, False),
    ("patch", 1, 1, False), ("patch", 2, 2, False),
    ("patch", 2, 0, True),
    ("pack", 7, 0, 0), ("pack", 7, 2, 0), ("pack", 5, 3, 0),
    ("pack", 4, 2, 1), ("pack", 2, 3, 1), ("pack", 0, 4, 0),
)
DEVELOP_SEEDS = (211, 227, 251)
RESERVED_SEEDS = (307, 331, 347)


def fork_deck(start, alphabet, step, incumbent, pair_cap, depth_power):
    """Score covered reference edges; never call a faulty implementation."""
    events = tuple(c for c in alphabet if c != ".")
    routes, graph = catalog(start, events, step)
    edge_keys = [(s, e) for s, row in graph.items() for e in row]
    bit = {edge: 1 << i for i, edge in enumerate(edge_keys)}
    depth = {i: len(routes[s]) + 1 for i, (s, _) in enumerate(edge_keys)}

    def encoded(trace):
        s, mask = start, 0
        for e in trace:
            if e != ".":
                mask |= bit[s, e]
                s = step(s, e)
        return mask

    def union(masks):
        result = 0
        for m in masks:
            result |= m
        return result

    # Reuse the exact prefix in the current trace whenever possible. A fresh
    # reference route can also introduce a pair of endings never covered before.
    opts = set()
    for s, row in graph.items():
        prefix = routes[s]
        for a, b in combinations(events, 2):
            if row[a] == row[b]:
                continue
            opts.add(tuple((prefix + e).ljust(WIDTH, ".") for e in (a, b)))
    for recipe in incumbent:
        prefix, s = "", start
        for a in recipe:
            if a == ".":
                continue
            for b in events:
                if step(s, a) != step(s, b):
                    opts.add((recipe, (prefix + b).ljust(WIDTH, ".")))
            s = step(s, a)
            prefix += a

    lookup = {r: encoded(r) for r in set(incumbent) | {r for pair in opts for r in pair}}
    weights = {i: d ** depth_power for i, d in depth.items()}

    def value(mask):
        count, weight = mask.bit_count(), 0
        while mask:
            lowest = mask & -mask
            weight += weights[lowest.bit_length() - 1]
            mask ^= lowest
        return weight, count

    current, churn, log = list(incumbent), 0, []
    while churn < SLOTS // 2:
        masks = [lookup[r] for r in current]
        old = union(masks)
        candidates = []
        for pair in sorted(opts):
            add = tuple(t for t in pair if t not in current)
            if not add or len(add) > pair_cap or len(add) > SLOTS // 2 - churn:
                continue
            cover = union(lookup[t] for t in add)
            fresh = cover & ~old
            if fresh:
                candidates.append((value(fresh), pair, add, cover))
        # Deterministic resource bound: retain the highest-scoring proposals.
        candidates.sort(key=lambda c: (-c[0][0], -c[0][1], c[1]))
        installed = False
        for gain, pair, add, cover in candidates[:384]:
            protected = set(pair) & set(current)
            slots = [i for i, r in enumerate(current) if r not in protected]
            for replace in combinations(slots, len(add)):
                kept = union(m for i, m in enumerate(masks) if i not in replace)
                if old & ~(kept | cover):
                    continue
                for i, new in zip(replace, add):
                    current[i] = new
                churn += len(add)
                log.append({"pair": pair, "slots": replace, "new_edges": gain[1]})
                installed = True
                break
            if installed:
                break
        if not installed:
            break
    return tuple(current), log


def run_panel(rows, faults, profile):
    hits_old, hits_new, results = set(), set(), []
    for name, seed, start, alphabet, step, incumbent in rows:
        kind, *params = profile
        if kind == "pack":
            candidate, edits = pack_deck(start, alphabet, step, incumbent, *params)
        else:
            pair_cap, power, compose = params
            base = new_policy(start, alphabet, step, incumbent, 0, True)[0] if compose else incumbent
            candidate, edits = fork_deck(start, alphabet, step, base, pair_cap, power)
        panel = faults[name]
        a = {key for key, fn in panel.items() if judge(start, step, fn, incumbent)}
        b = {key for key, fn in panel.items() if judge(start, step, fn, candidate)}
        hits_old |= {(name, seed, key) for key in a}
        hits_new |= {(name, seed, key) for key in b}
        results.append({"task": name, "seed": seed, "before": len(a), "after": len(b),
                        "total": len(panel), "gained": sorted(b - a), "lost": sorted(a - b),
                        "pairs": len(edits)})
    return hits_old, hits_new, results


def develop():
    from einherjar.transfer_fixtures import CONTRACTS, fault_panel
    from einherjar.transfer_confirmation import confirmation_faults
    from einherjar.transfer_final import FINAL_CONTRACTS, final_faults
    from einherjar.deep_reserved import CONTRACTS as DEEP, reserved
    from einherjar.fork_reserved import CONTRACTS as FIRST_FORK, variants as first_variants
    panels = [
        (list(prepared(CONTRACTS, (7, 19, 41))), fault_panel()),
        (list(prepared(CONTRACTS, (83, 109, 127))), confirmation_faults()),
        (list(prepared(FINAL_CONTRACTS, (149, 173, 197))), final_faults()),
        (list(prepared(DEEP, DEVELOP_SEEDS)), reserved()),
        (list(prepared(FIRST_FORK, (269, 277, 293))), first_variants()),
    ]
    selected, best_gain, history = None, 0, []
    for profile in PROFILES:
        a, b = set(), set()
        for idx, (rows, panel) in enumerate(panels):
            old, new, _ = run_panel(rows, panel, profile)
            a |= {(idx, *hit) for hit in old}
            b |= {(idx, *hit) for hit in new}
        # Only the shipped deck is entitled to coverage preservation. An
        # exploratory contender has not earned a permanent veto.
        gained = len(b - a)
        accepted = not (a - b) and gained > best_gain
        if accepted:
            selected, best_gain = profile, gained
        history.append({"profile": profile, "accepted": accepted, "before": len(a),
                        "after": len(b), "lost": sorted(a - b), "new": sorted(b - a)})
    return selected, history


def campaign():
    selected, training = develop()
    report = {"training": training, "profile": selected, "budget": [SLOTS, WIDTH],
              "status": "keep-profile-one", "reserved": []}
    if selected is None:
        return report
    from einherjar.fork_confirmation import CONTRACTS, variants
    frozen = list(prepared(CONTRACTS, RESERVED_SEEDS))
    a, b, rows = run_panel(frozen, variants(), selected)
    passes = not a - b and all(
        len({f for n, _, f in b - a if n == name}) >= 2
        and len({s for n, s, _ in b - a if n == name}) >= 2
        for name, *_ in CONTRACTS
    )
    report["status"] = "qualified" if passes else "keep-profile-one"
    report["reserved"] = rows
    return report


if __name__ == "__main__":
    import json
    print(json.dumps(campaign(), ensure_ascii=False, indent=2))

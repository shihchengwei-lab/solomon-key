"""Develop an input generator that reaches more late lifecycle transitions."""
from collections import Counter, deque
from itertools import product

from einherjar.forge import profile_one
from einherjar.transfer import SLOTS, WIDTH, generic, judge


def catalog(start, events, step):
    routes = {start: ""}
    queue = deque([start])
    graph = {}
    while queue:
        s = queue.popleft()
        prefix = routes[s]
        if len(prefix) >= WIDTH:
            continue
        graph[s] = {}
        for e in events:
            n = graph[s][e] = step(s, e)
            if n not in routes:
                routes[n] = prefix + e
                queue.append(n)
    return routes, graph


def new_policy(start, alphabet, step, incumbent, power, splice=False):
    """Keep every covered state/event pair, then buy coverage deeper in the graph."""
    events = tuple(c for c in alphabet if c != ".")
    routes, graph = catalog(start, events, step)

    def edges(trace):
        out = set()
        s = start
        for e in trace:
            if e != ".":
                out.add((s, e))
                s = step(s, e)
        return out

    targets = tuple((s, e) for s, row in graph.items() for e in row)
    weights = {p: (1 + len(routes[p[0]])) ** power for p in targets}
    deck = list(incumbent)
    map_edges = [edges(t) for t in deck]
    log = []

    def extend(trace, missing):
        s = start
        for e in trace:
            if e != ".":
                s = step(s, e)
        seen = edges(trace)
        while len(trace) < WIDTH and s in graph:
            # Favor missing transitions, with one-step lookahead to avoid loops.
            def key(e):
                n = graph[s][e]
                direct = weights.get((s, e), 0) if (s, e) in missing - seen else 0
                next_best = max((weights.get((n, f), 0) for f in graph.get(n, {})
                                 if (n, f) in missing - seen and (n, f) != (s, e)), default=0)
                return direct * 2 + next_best, n != s

            e = max(events, key=key)
            if key(e)[0] == 0:
                break
            trace += e
            seen.add((s, e))
            s = graph[s][e]
        return trace.ljust(WIDTH, ".")

    for _ in range(SLOTS // 2):
        counts = Counter(x for row in map_edges for x in row)
        missing = set(targets) - counts.keys()
        unique = [{e for e in row if counts[e] == 1} for row in map_edges]
        best, choice = (0, 0), None
        def consider(trace, slots):
            nonlocal best, choice
            covered = edges(trace)
            gained = covered & missing
            value = sum(weights.get(e, 0) for e in gained), len(gained)
            if value > best:
                for slot in slots:
                    if unique[slot] <= covered:
                        best, choice = value, (slot, trace, covered, gained)
                        break

        for s, e in targets:
            if (s, e) in missing:
                consider(extend(routes[s] + e, missing), range(SLOTS))
        if splice:
            for slot, trace in enumerate(deck):
                for length in range(WIDTH):
                    prefix = trace[:length].replace(".", "")
                    if not unique[slot] <= edges(prefix):
                        continue
                    for e in events:
                        consider(extend(prefix + e, missing), (slot,))
        if choice is None:
            break
        slot, trace, covered, gained = choice
        deck[slot], map_edges[slot] = trace, covered
        log.append({"slot": slot, "added": len(gained),
                    "deepest_added": max(len(routes[s]) + 1 for s, _ in gained)})
    return tuple(deck), log


PROFILES = ((0, False), (1, False), (2, False), (0, True), (1, True), (2, True))


def prepared(contracts, seeds):
    for name, start, alphabet, step in contracts:
        for seed in seeds:
            champion, _ = profile_one(start, alphabet, step, generic(alphabet, seed))
            yield name, seed, start, alphabet, step, champion


def compare(rows, fault_maps, profile):
    results, old, new = [], set(), set()
    for name, seed, start, alphabet, step, before in rows:
        after, rounds = new_policy(start, alphabet, step, before, *profile)
        panel = fault_maps[name]
        a = {k for k, fn in panel.items() if judge(start, step, fn, before)}
        b = {k for k, fn in panel.items() if judge(start, step, fn, after)}
        old |= {(name, seed, k) for k in a}
        new |= {(name, seed, k) for k in b}
        results.append({"task": name, "seed": seed, "total": len(panel),
                        "before": len(a), "after": len(b),
                        "lost": sorted(a - b), "added": sorted(b - a), "rounds": rounds})
    return old, new, results


def develop():
    from einherjar.transfer_fixtures import CONTRACTS, fault_panel
    from einherjar.transfer_confirmation import confirmation_faults
    from einherjar.transfer_final import FINAL_CONTRACTS, final_faults

    pools = [(CONTRACTS, (7, 19, 41), fault_panel()),
             (CONTRACTS, (83, 109, 127), confirmation_faults()),
             (FINAL_CONTRACTS, (149, 173, 197), final_faults())]
    rehearsals = [(list(prepared(contracts, seeds)), faults) for contracts, seeds, faults in pools]
    log, selected, best = [], None, set()
    for profile in PROFILES:
        a, b, rows = set(), set(), []
        for idx, (deck_rows, panel) in enumerate(rehearsals):
            old, new, r = compare(deck_rows, panel, profile)
            a |= {(idx, *hit) for hit in old}
            b |= {(idx, *hit) for hit in new}
            rows.extend(r)
        improved = b - a
        promoted = not (a - b) and best < improved
        if promoted:
            selected, best = profile, improved
        log.append({"profile": profile, "accepted": promoted, "before": len(a), "after": len(b),
                    "lost": sorted(a - b), "added": sorted(improved), "cases": [{k: v for k, v in row.items() if k != "rounds"} for row in rows]})
    return selected, log


def campaign():
    selected, training = develop()
    if selected is None:
        return {"status": "keep-profile-one", "training": training}
    from einherjar.deep_reserved import CONTRACTS, reserved
    # The candidate has been chosen before the new workflow variants are loaded.
    old, new, rows = compare(list(prepared(CONTRACTS, (211, 227, 251))), reserved(), selected)
    passed = not (old - new) and all(
        len({k for task, seed, k in new - old if task == name}) >= 2
        and len({seed for task, seed, k in new - old if task == name}) >= 2
        for name, _, _, _ in CONTRACTS
    )
    return {"status": "qualified" if passed else "keep-profile-one", "profile": selected,
            "training": training, "transfer": rows, "budget": [SLOTS, WIDTH]}


if __name__ == "__main__":
    import json
    print(json.dumps(campaign(), ensure_ascii=False, indent=2))

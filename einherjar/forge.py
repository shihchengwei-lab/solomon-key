"""Second Valhalla RSI pass. The old transfer panel is now training data."""
from collections import Counter, deque
from itertools import product
import json

from einherjar.transfer import (
    SEEDS, evidence, evolve, feature_matrix, generic, judge, trace_features,
)
from einherjar.retry_reserved import RESERVED_FAULTS, RESERVED_SPECS
from valhalla import SLOTS, WIDTH, _frozen_after_learning, baseline, hits, shortest, table


def repair_retry():
    current, _ = _frozen_after_learning(baseline())
    cases = table(RESERVED_SPECS, RESERVED_FAULTS)
    known = old = hits(current, cases)
    log = []
    for _ in range(SLOTS):
        candidates = sorted({w.ljust(WIDTH, ".") for (spec, fault), label in cases.items()
                             if label not in known and (w := shortest(spec, fault))})
        best = None
        best_found = known
        for slot, trace in product(range(SLOTS), candidates):
            proposal = current[:slot] + (trace,) + current[slot + 1:]
            found = hits(proposal, cases)
            if known <= found and len(found) > len(best_found):
                best, best_found = (slot, trace, proposal), found
        if best is None:
            break
        slot, trace, current = best
        log.append({"slot": slot, "witness": trace.rstrip("."), "added": sorted(best_found - known)})
        known = best_found
    return {**evidence(old, known), "total": len(cases), "rounds": log, "deck": current}


def atlas(start, alphabet, step, incumbent, *, deep=False):
    """Pack every observable edge into a few 12-step walks where possible."""
    alphabet = alphabet.replace(".", "")
    states = [start]
    routes = {start: ""}
    graph = {}
    for state in states:
        graph[state] = {e: step(state, e) for e in alphabet}
        for event, nxt in graph[state].items():
            if nxt not in routes:
                routes[nxt] = routes[state] + event
                states.append(nxt)

    def edges(recipe):
        return trace_features(start, step, lambda x: x, recipe)[0]

    def grow(uncovered, prefer_depth):
        state, path = start, ""
        if prefer_depth and uncovered:
            source, e, state = min(uncovered, key=lambda t: (-len(routes[t[0]]), routes[t[0]], t[1]))
            path = routes[source] + e
            uncovered -= edges(path)
        while len(path) < WIDTH:
            # BFS to the nearest uncovered transition; deterministic ties.
            queue = deque([(state, "")])
            visited = {state}
            target = None
            while queue and target is None:
                here, route = queue.popleft()
                if len(route) >= WIDTH - len(path):
                    continue
                for e, nxt in graph[here].items():
                    edge = (here, e, nxt)
                    if edge in uncovered:
                        target = route + e, nxt
                        break
                    if nxt not in visited:
                        visited.add(nxt)
                        queue.append((nxt, route + e))
            if target is None:
                break
            route, state = target
            path += route
            uncovered -= edges(path)
        return path.ljust(WIDTH, ".")

    deck = list(incumbent)
    coverage = [edges(r) for r in deck]
    goal = {(state, e, nxt) for state, row in graph.items() for e, nxt in row.items()}
    rounds = []
    for i in range(SLOTS // 2):
        counts = Counter(e for fs in coverage for e in fs)
        trial = grow({t for t in goal - counts.keys() if len(routes[t[0]]) < WIDTH},
                     deep is True or deep == "alternate" and i % 2 == 0)
        fs = edges(trial)
        if not fs - counts.keys():
            break
        eligible = [i for i, old in enumerate(coverage)
                    if all(counts[e] > 1 or e in fs for e in old)]
        if not eligible:
            break
        slot = min(eligible, key=lambda i: (len(coverage[i]), i))
        deck[slot], coverage[slot] = trial, fs
        rounds.append(slot)
    return tuple(deck), rounds


def deep_atlas(start, alphabet, step, deck):
    return atlas(start, alphabet, step, deck, deep=True)


def alternating_atlas(start, alphabet, step, deck):
    return atlas(start, alphabet, step, deck, deep="alternate")


def profile_one(start, alphabet, step, deck):
    return evolve(feature_matrix(start, alphabet, step, lambda s: s, deck), deck, (1, 0))


def measure(prepared, faults):
    result = []
    for name, start, step, seed, before, after, rounds in prepared:
        panel = faults[name]
        old = {k for k, f in panel.items() if judge(start, step, f, before)}
        new = {k for k, f in panel.items() if judge(start, step, f, after)}
        result.append({"workflow": name, "seed": seed, "total": len(panel),
                       **evidence(old, new), "replacements": len(rounds)})
    return result


def prepare(contracts, seeds, selector):
    rows = []
    for name, start, alphabet, step in contracts:
        for seed in seeds:
            before = generic(alphabet, seed)
            after, rounds = selector(start, alphabet, step, before)
            rows.append((name, start, step, seed, before, after, rounds))
    return rows


def coverage_added(rows):
    return {(r["workflow"], r["seed"], f) for r in rows for f in r["added"]}


def campaign(load_final=None):
    from einherjar.transfer_fixtures import CONTRACTS, fault_panel
    from einherjar.transfer_confirmation import confirmation_faults
    from einherjar.transfer_final import FINAL_CONTRACTS

    training = ((SEEDS, fault_panel()), ((83, 109, 127), confirmation_faults()))
    champion = profile_one
    known = set()
    rounds = []
    for selector in (profile_one, atlas, deep_atlas, alternating_atlas):
        rows = [row for seeds, panel in training
                for row in measure(prepare(CONTRACTS, seeds, selector), panel)]
        positive = coverage_added(rows)
        promote = not any(row["lost"] for row in rows) and known < positive
        new, removed = sorted(positive - known), sorted(known - positive)
        if promote:
            champion, known = selector, positive
        rounds.append({"selector": selector.__name__, "promoted": promote,
                       "before": sum(r["before"] for r in rows),
                       "after": sum(r["after"] for r in rows),
                       "lost": sum(len(r["lost"]) for r in rows),
                       "new_vs_champion": new, "lost_vs_champion": removed,
                       "rehearsals": rows})

    retry = repair_retry()
    frozen = prepare(FINAL_CONTRACTS, (149, 173, 197), champion)
    if load_final is None:
        from einherjar.transfer_final import final_faults
        load_final = final_faults
    final = measure(frozen, load_final())
    by_workflow = {name: [r for r in final if r["workflow"] == name]
                   for name, *_ in FINAL_CONTRACTS}
    ready = (retry["after"] == retry["total"] and not retry["lost"]
             and not any(r["lost"] for r in final)
             and all(sum(bool(r["added"]) for r in rows) >= 2
                     and len({f for r in rows for f in r["added"]}) >= 2
                     for rows in by_workflow.values()))
    return {"selected": champion.__name__, "development": rounds, "retry": retry,
            "fresh_transfer": final, "ready_for_matched_trial": ready,
            "budget": [SLOTS, WIDTH]}


if __name__ == "__main__":
    print(json.dumps(campaign(), indent=2))

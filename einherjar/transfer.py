"""A contract-only generator: learn a trace selection rule on retry, freeze
it, then move the same rule across workflows without training on their bugs.
"""
from collections import Counter
from itertools import product
from random import Random

from einherjar import retry_contract as retry
from valhalla import WIDTH, SLOTS, _frozen_after_learning, baseline, hits, table

SEEDS = (7, 19, 41)
# Frozen before scoring. One replaced slot per round; preserve observed
# behavior of the existing deck. Leave half of each generic deck intact.
PROFILES = ((1, 0), (1, 1), (2, 1), (3, 1))


def trace_features(start, step, observe, recipe):
    features = (set(), set(), set())
    state = start
    history = []
    for event in recipe:
        before = observe(state)
        state = step(state, event)
        after = observe(state)
        if event == ".":
            continue
        edge = (before, event, after)
        features[0].add(edge)
        history.append(edge)
        if len(history) >= 2:
            features[1].add(tuple(history[-2:]))
        if len(history) >= 3:
            features[2].add(tuple(history[-3:]))
    return features


def recipes(start, alphabet, step):
    """Shortest route to each *internal* state plus all three-event probes."""
    alphabet = tuple(c for c in alphabet if c != ".")
    frontier = [(start, "")]
    seen = {start}
    pool = set()
    for state, prefix in frontier:
        for suffix in product(alphabet, repeat=3):
            pool.add((prefix + "".join(suffix)).ljust(WIDTH, "."))
        if len(prefix) == WIDTH - 3:
            continue
        for event in alphabet:
            nxt = step(state, event)
            if nxt not in seen:
                seen.add(nxt)
                frontier.append((nxt, prefix + event))
    return sorted(pool)


def feature_matrix(start, alphabet, step, observe, incumbent):
    return {r: trace_features(start, step, observe, r)
            for r in sorted(set(recipes(start, alphabet, step)) | set(incumbent))}


def evolve(matrix, incumbent, profile):
    depth, preserve = profile
    current = list(incumbent)
    rounds = []
    for _ in range(SLOTS // 2):
        counts = [Counter(x for r in current for x in matrix[r][k])
                  for k in range(depth)]
        unique = [(slot, [set(x for x in matrix[old][k] if counts[k][x] == 1)
                          for k in range(depth)]) for slot, old in enumerate(current)]
        proposal = None
        best = (0,) * depth
        used = set(current)
        for candidate, fs in matrix.items():
            if candidate in used:
                continue
            gains = [len(fs[k] - counts[k].keys()) for k in range(depth)]
            for slot, losses in unique:
                if preserve and losses[0] - fs[0]:
                    continue
                delta = tuple(gains[k] - len(losses[k] - fs[k])
                              for k in reversed(range(depth)))
                if delta > best:
                    best, proposal = delta, (slot, candidate)
        if proposal is None:
            break
        slot, recipe = proposal
        current[slot] = recipe
        rounds.append({"slot": slot, "recipe": recipe, "net_added": best})
    return tuple(current), rounds


def retry_step(spec):
    def apply(state, token):
        event, amount = retry.realize(token, state)
        nxt = retry.step(spec, state, event, amount)
        # The contract is invariant to the clock origin; keep only time left.
        due = None if nxt.due is None else nxt.due - nxt.clock
        return retry.State(nxt.phase, 0, nxt.attempt, due)
    return apply


def panels():
    from einherjar.transfer_fixtures import CONTRACTS, fault_panel
    return CONTRACTS, fault_panel


def judge(start, step, mutant_step, deck):
    for trace in deck:
        ref = alt = start
        for event in trace:
            ref, alt = step(ref, event), mutant_step(alt, event)
            if ref != alt:
                return True
    return False


def generic(alphabet, seed):
    rng = Random(seed)
    return tuple("".join(rng.choices(alphabet, k=WIDTH)) for _ in range(SLOTS))


def evidence(old, new):
    return {"before": len(old), "after": len(new), "added": sorted(new - old),
            "lost": sorted(old - new)}


def campaign(load_panels=panels):
    from einherjar.retry_reserved import RESERVED_FAULTS, RESERVED_SPECS

    original, _ = _frozen_after_learning(baseline())
    # The old reserved cases are now development material.
    dev = table(RESERVED_SPECS, RESERVED_FAULTS)
    old = hits(original, dev)
    history = []
    champion = None
    matrices = [feature_matrix(retry.State(), retry.TOKENS, retry_step(s), retry.observe, original)
                for s in RESERVED_SPECS]
    for profile in PROFILES:
        decks = [evolve(matrix, original, profile)[0] for matrix in matrices]
        new = set().union(*(hits(deck, {key: label for key, label in dev.items()
                                       if key[0] == spec})
                            for spec, deck in zip(RESERVED_SPECS, decks)))
        row = {"profile": profile, **evidence(old, new)}
        history.append(row)
        if old <= new and (champion is None or row["after"] > champion["after"]):
            champion = row
    if champion is None:
        return {"status": "retry-regression", "retry": history}

    contracts, load_faults = load_panels()
    frozen = []
    for name, start, alphabet, step in contracts:
        for seed in SEEDS:
            before = generic(alphabet, seed)
            matrix = feature_matrix(start, alphabet, step, lambda s: s, before)
            after, rounds = evolve(matrix, before, champion["profile"])
            frozen.append((name, start, step, seed, before, after, rounds))
    # Transfer scoring deliberately has no feedback path to the selector.
    faults = load_faults()
    transfer = []
    for name, start, step, seed, before, after, rounds in frozen:
        panel = faults[name]
        old = {key for key, mutant in panel.items() if judge(start, step, mutant, before)}
        new = {key for key, mutant in panel.items() if judge(start, step, mutant, after)}
        transfer.append({"workflow": name, "seed": seed, "total": len(panel),
                         **evidence(old, new), "replacements": len(rounds)})
    confidence = (
        champion["after"] == len(dev)
        and not any(row["lost"] for row in transfer)
        and all(sum(row["after"] > row["before"] for row in transfer
                    if row["workflow"] == name) >= 2 for name, *_ in contracts)
    )
    return {"status": "ready-for-matched-trial" if confidence else "keep-rehearsing",
            "retry": history, "selected_profile": champion["profile"],
            "transfer": transfer, "budget": [SLOTS, WIDTH]}


if __name__ == "__main__":
    import json
    print(json.dumps(campaign(), indent=2))

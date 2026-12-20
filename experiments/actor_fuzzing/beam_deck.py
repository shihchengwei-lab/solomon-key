"""Pack behavior-rich multi-transition walks from the finite reference model."""
from collections import defaultdict
from random import Random

from . import calibrated_deck, planner, suffix_deck
from goetia import bathin


def pick(task, decks, weights, seed=0):
    padded = planner._padding(task)
    model = padded["model"]
    start, edges, observe = model["start"], model["edges"], model["observe"]
    resources = padded.get("resources") or {}
    local = padded.get("resource_observations") or {}
    events = list(dict.fromkeys(e for e in padded["alphabet"] if e != "."))
    Random(seed).shuffle(events)
    if not events:
        return list(decks[0])

    suffixes = suffix_deck.witnesses(model, events, limit=3)
    ids = {}
    def mask(k):
        return ids.setdefault(k, 1 << len(ids))

    # Maintain two distinct histories per state at each depth, then cap the
    # global live beam. Local projections determine simultaneous readiness.
    front = [(start, "", 0, 0, frozenset())]
    probes = {}
    for _ in range(bathin.WIDTH):
        expanded = defaultdict(dict)
        for at, word, risk, breadth, seen in front:
            for e in events:
                nxt, target = edges[at][e], resources.get(e)
                activity = frozenset(p for p, field in local.items() if field[at] != field[start]) if local else seen
                after = seen | {target} if target is not None and at != nxt else seen
                engaged = target in activity and len(activity) >= 2
                nxt_risk = risk
                if engaged:
                    theirs = tuple(sorted((repr(peer), repr(field[at]))
                                          for peer, field in local.items() if peer != target))
                    nxt_risk |= mask(("operation", e, theirs, at == nxt, observe[at] == observe[nxt]))
                if local and observe[at] != observe[nxt] and all(
                        field[at] == field[nxt] for field in local.values()):
                    nxt_risk |= mask(("shared", e, repr(observe[nxt])))
                nxt_breadth = breadth | mask(("edge", at, e))
                child = (nxt, word + e, nxt_risk, nxt_breadth, after)
                expanded[nxt].setdefault((nxt_risk, nxt_breadth), child)
        def merit(node):
            return (3 * node[2].bit_count() + node[3].bit_count(), node[2].bit_count())
        front = [r for rows in expanded.values()
                 for r in sorted(rows.values(), key=merit, reverse=True)[:2]]
        front.sort(key=merit, reverse=True)
        front = front[:48]
        for at, word, _r, _b, _a in front:
            probes.setdefault(word.ljust(bathin.WIDTH, "."))
            for suffix in tuple(suffixes[at])[:2]:
                if len(word + suffix) <= bathin.WIDTH:
                    probes.setdefault((word + suffix).ljust(bathin.WIDTH, "."))

    features, baseline = calibrated_deck.prepare(padded, [*decks, probes])
    original = tuple(dict.fromkeys(decks[0]))
    unique = {}
    zero = (0,) * 4
    def fold(words):
        seen = zero
        for w in words:
            seen = tuple(a | b for a, b in zip(seen, features[w]))
        return seen
    for w in original:
        other = fold(x for x in original if x != w)
        unique[w] = tuple(a & ~b for a, b in zip(features[w], other))
    essential = tuple(0 if i == 0 else
                      fold_masks(m[i] for m in unique.values()) for i in range(4))

    def rank(m, style):
        schemes = ((2, 6, 4, 5), (2, 5, 6, 3), (1, 7, 2, 7))
        base = sum(a * b.bit_count() for a, b in zip(schemes[style], m))
        kept = sum((a & b).bit_count() for a, b in zip(essential[1:], m[1:]))
        retained = sum((a & b).bit_count() for a, b in zip(baseline[1:], m[1:]))
        return base + max(4, weights[4]) * kept + retained, kept

    packs = [list(d) for d in decks]
    for style in range(3):
        chosen, seen, available = [], zero, dict.fromkeys(features)
        for _ in range(bathin.SLOTS):
            if not available:
                available = dict.fromkeys(features)
            winner = max(available, key=lambda w: rank(tuple(
                a | b for a, b in zip(seen, features[w])), style))
            available.pop(winner)
            chosen.append(winner)
            seen = tuple(a | b for a, b in zip(seen, features[winner]))
        packs.append(chosen)
    deck = list(max(packs, key=lambda words: rank(fold(words), 0)))

    for _ in range(2):
        best, high = None, rank(fold(deck), 0)
        for index in range(len(deck)):
            others = fold(w for i, w in enumerate(deck) if i != index)
            for w, row in features.items():
                if w in deck:
                    continue
                score = rank(tuple(a | b for a, b in zip(others, row)), 0)
                if score > high:
                    best, high = (index, w), score
        if best is None:
            break
        index, word = best
        deck[index] = word
    return deck


def fold_masks(values):
    result = 0
    for value in values:
        result |= value
    return result


def plan_task(task, seed, weights=calibrated_deck.DEFAULT_WEIGHTS):
    padded = planner._padding(task)
    decks = [planner.plan_task(padded, seed), suffix_deck.plan_task(padded, seed)]
    deck = pick(padded, decks, weights, seed)
    return deck if "." in task["alphabet"] else [w.replace(".", "") for w in deck]

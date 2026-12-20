"""Repack a reference-only pool with targeted cross-object continuations."""
from collections import defaultdict

from . import calibrated_deck, planner, suffix_deck
from goetia import bathin


def pick(task, decks, weights):
    task = planner._padding(task)
    model = task["model"]
    edges, obs, start = model["edges"], model["observe"], model["start"]
    resources = task.get("resources") or {}
    projections = task.get("resource_observations") or {}
    events = tuple(e for e in task["alphabet"] if e != ".")
    width = bathin.WIDTH
    paths = planner._shortest(model, events, width - 3)
    extra, frontier = {}, [(start, "", frozenset())]
    for _ in range(6):
        candidates = defaultdict(dict)
        for at, prefix, active in frontier:
            for e in events:
                nxt, target = edges[at][e], resources.get(e)
                if nxt == at:
                    continue
                now = frozenset(p for p, obs in projections.items()
                                if obs[nxt] != obs[start]) if projections else (
                                    active | {target} if target is not None else active)
                options = candidates[nxt]
                if len(options) < 3 and (now, target) not in options:
                    options[now, target] = (nxt, prefix + e, now)
        frontier = [row for rows in candidates.values() for row in rows.values()]
        for at, prefix, active in frontier:
            if len(active) >= 2:
                extra.setdefault((at, active), prefix)
    prefixes = dict.fromkeys(list(paths.items()) +
                              [(state, path) for (state, _), path in extra.items()])
    by_peer = defaultdict(list)
    for e in events:
        by_peer[resources.get(e)].append(e)
    additions = {}
    for at, prefix in prefixes:
        for e in events:
            nxt = edges[at][e]
            for peer, choices in by_peer.items():
                if peer is None or peer == resources.get(e):
                    continue
                def rank(f):
                    end = edges[nxt][f]
                    return obs[end] != obs[nxt], end != nxt
                selected = sorted(choices, key=rank, reverse=True)[:2]
                for f in selected:
                    word = prefix + e + f
                    if len(word) <= width:
                        additions.setdefault(word.ljust(width, "."))
                    if len(word) < width:
                        end = edges[nxt][f]
                        g = next((k for k in choices if obs[edges[end][k]] != obs[end]), f)
                        additions.setdefault((word + g).ljust(width, "."))
    features, baseline = calibrated_deck.prepare(task, [*decks, additions])
    bits = {}
    def guard(word):
        before, mask = start, 0
        for e in word.replace(".", ""):
            after = edges[before][e]
            if projections and all(p[before] == p[after] for p in projections.values()) and obs[before] != obs[after]:
                key = e, repr(obs[before]), repr(obs[after])
                mask |= bits.setdefault(key, 1 << len(bits))
            before = after
        return mask

    all_masks = {w: (*row, guard(w)) for w, row in features.items()}
    def fold(words):
        seen = (0,) * 5
        for w in words:
            seen = tuple(a | b for a, b in zip(seen, all_masks[w]))
        return seen

    incumbent = fold(decks[0])
    def score(masks, style):
        mix = ((1, 6, 3, 5, 5), (2, 4, 6, 3, 7), (1, 8, 3, 7, 4))[style]
        retained = sum((want & got).bit_count() for want, got in zip(incumbent[1:], masks[1:]))
        return sum(x * y.bit_count() for x, y in zip(mix, masks)) + weights[4] * retained, retained

    def pack(seed, style):
        deck = list(seed)
        seen = fold(deck)
        remain = dict.fromkeys(w for w in all_masks if w not in deck)
        for _ in range(bathin.SLOTS - len(deck)):
            if not remain:
                remain = dict.fromkeys(all_masks)
            winner = max(remain, key=lambda w: score(tuple(
                a | b for a, b in zip(seen, all_masks[w])), style))
            remain.pop(winner)
            deck.append(winner)
            seen = tuple(a | b for a, b in zip(seen, all_masks[winner]))
        return deck

    greedy = [pack((), style) for style in range(3)]
    initial = [*decks, *greedy]
    deck = list(max(initial, key=lambda d: score(fold(d), 0)))
    for _ in range(3):
        best, high = None, score(fold(deck), 0)
        for i in range(len(deck)):
            other = fold(w for j, w in enumerate(deck) if j != i)
            for w, row in all_masks.items():
                if w in deck:
                    continue
                merit = score(tuple(a | b for a, b in zip(other, row)), 0)
                if merit > high:
                    best, high = (i, w), merit
        if best is None:
            break
        i, w = best
        deck[i] = w
    return deck


def plan_task(task, seed, weights=calibrated_deck.DEFAULT_WEIGHTS):
    padded = planner._padding(task)
    decks = [planner.plan_task(padded, seed), suffix_deck.plan_task(padded, seed)]
    result = pick(padded, decks, weights)
    return result if "." in task["alphabet"] else [w.replace(".", "") for w in result]

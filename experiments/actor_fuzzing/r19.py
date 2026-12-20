"""Choose finite functional references by synthetic destination perturbations."""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations

from . import calibrated_deck, planner, suffix_deck


def pick(task, decks, weights):
    task = planner._padding(task)
    original = decks[0]
    prepared = calibrated_deck.prepare(task, decks)
    pool = prepared[0]
    model = task["model"]
    edges, obs, start = model["edges"], model["observe"], model["start"]
    projections = task.get("resource_observations") or {}
    resources = task.get("resources") or {}
    parts = tuple(projections)
    ids = {}
    loc = {s: tuple(repr(projections[p][s]) for p in parts) for s in edges}
    by_loc = defaultdict(list)
    by_obs = defaultdict(list)
    by_slice = defaultdict(list)
    for s in edges:
        by_loc[loc[s]].append(s)
        by_obs[repr(obs[s])].append(s)
        for i in range(len(parts)):
            by_slice[i, loc[s][:i] + loc[s][i + 1:]].append(s)

    @lru_cache(maxsize=None)
    def alternatives(at, e):
        good = edges[at][e]
        grouped = {"stale-state": [at], "latent-alternate": by_obs[repr(obs[good])]}
        if parts:
            grouped["nonlocal-observation"] = [
                wrong for wrong in by_loc[loc[good]] if obs[wrong] != obs[good]]
        for i, name in enumerate(parts):
            if name != resources.get(e):
                grouped[("peer-field", name)] = [
                    wrong for wrong in by_slice[i, loc[good][:i] + loc[good][i + 1:]]
                    if loc[wrong][i] != loc[good][i]]
        return [(key, tuple(s for s in choices if s != good)[:8])
                for key, choices in grouped.items()]

    @lru_cache(maxsize=60000)
    def distinguishes(good, wrong, tail):
        if obs[good] != obs[wrong]:
            return True
        for e in tail:
            good, wrong = edges[good][e], edges[wrong][e]
            if good == wrong:
                break
            if obs[good] != obs[wrong]:
                return True
        return False

    exact_ids, coarse_ids, strong_ids = {}, {}, {}
    actions = task.get("actions") or {}

    def bit(table, key):
        return table.setdefault(key, 1 << len(table))

    masks = {}
    for word in pool:
        at, exact, coarse, strong, walked = start, 0, 0, 0, 0
        compact = word.replace(".", "")
        for i, e in enumerate(compact):
            good = edges[at][e]
            walked |= bit(ids, (at, e))
            target = resources.get(e)
            local = projections.get(target)
            peer_status = tuple(m[at] != m[start] for r, m in projections.items() if r != target)
            for kind, wrongs in alternatives(at, e):
                found = [wrong for wrong in wrongs if distinguishes(good, wrong, compact[i + 1:])]
                if not found:
                    continue
                exact |= bit(exact_ids, (at, e, kind))
                key = (target, actions.get(e, e), kind, bool(local and local[at] != local[start]),
                       any(peer_status), good == at, bool(local and local[at] != local[good]))
                coarse |= bit(coarse_ids, key)
                same_obs = [w for w in found if obs[w] == obs[good]]
                delayed = bool(same_obs and any(resources.get(c) not in (target, None)
                                                for c in compact[i + 1:]))
                if kind == "nonlocal-observation" or delayed:
                    strong |= bit(strong_ids, key)
            at = good
        masks[word] = strong, coarse, exact, walked

    def union(a, b):
        return tuple(x | y for x, y in zip(a, b))

    def fold(words):
        out = (0, 0, 0, 0)
        for word in words:
            out = union(out, masks[word])
        return out

    incumbent = fold(original)
    required = incumbent[0]

    def score(bits):
        a, b, c, d = bits
        return ((a & required).bit_count(),
                12 * a.bit_count() + 5 * b.bit_count() + 2 * c.bit_count() + d.bit_count()
                + 2 * (b & incumbent[1]).bit_count() + (d & incumbent[3]).bit_count())

    global_pool = sorted(masks, key=lambda w: score(masks[w]), reverse=True)[:120]
    global_pool = list(dict.fromkeys([*original, *decks[1], *global_pool]))

    def optimize(seed):
        deck = list(seed)
        for _ in range(7):
            high = score(fold(deck))
            choice = None
            for slots in (*[(i,) for i in range(len(deck))], *combinations(range(len(deck)), 2)):
                other = fold(w for i, w in enumerate(deck) if i not in slots)
                missing = required & ~other[0]
                candidates = [w for w in global_pool if w not in deck]
                candidates.extend(deck[i] for i in slots)
                if len(slots) == 1:
                    choices = ((w,) for w in candidates if not missing & ~masks[w][0])
                    if high[0] < required.bit_count():
                        choices = ((w,) for w in candidates)
                else:
                    candidates.sort(key=lambda w: ((masks[w][0] & missing).bit_count(),
                                     score(union(other, masks[w]))), reverse=True)
                    best_words = list(dict.fromkeys([*candidates[:18], *(deck[i] for i in slots)]))
                    choices = combinations(best_words, 2)
                for words in choices:
                    scored = score(union(other, fold(words)))
                    if scored > high:
                        high, choice = scored, (slots, words)
            if choice is None:
                break
            slots, words = choice
            for slot, word in zip(slots, words):
                deck[slot] = word
        return deck

    return max((optimize(original), optimize(decks[1])), key=lambda deck: score(fold(deck)))


def plan_task(task, seed, weights=calibrated_deck.DEFAULT_WEIGHTS):
    padded = planner._padding(task)
    decks = [planner.plan_task(padded, seed), suffix_deck.plan_task(padded, seed)]
    result = pick(padded, decks, weights)
    return result if "." in task["alphabet"] else [w.replace(".", "") for w in result]

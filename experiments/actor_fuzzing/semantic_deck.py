"""Choose finite functional references by synthetic destination perturbations."""
from collections import defaultdict
from functools import lru_cache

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

    masks = {}
    for word in pool:
        at, mask = start, 0
        compact = word.replace(".", "")
        for i, e in enumerate(compact):
            good = edges[at][e]
            for kind, wrongs in alternatives(at, e):
                # One point per exact transition/mechanism, not per alias.
                if any(distinguishes(good, wrong, compact[i + 1:]) for wrong in wrongs):
                    mask |= ids.setdefault((at, e, kind), 1 << len(ids))
            at = good
        masks[word] = mask

    def fold(words):
        mask = 0
        for word in words:
            mask |= masks[word]
        return mask

    baseline = fold(original)
    deck = list(original)
    for _ in range(5):
        high, best = fold(deck).bit_count(), None
        for slot in range(len(deck)):
            others = fold(w for i, w in enumerate(deck) if i != slot)
            needed = baseline & ~others
            for word, bits in masks.items():
                if word in deck or needed & ~bits:
                    continue
                score = (others | bits).bit_count()
                if score > high:
                    best, high = (slot, word), score
        if best is None:
            break
        slot, word = best
        deck[slot] = word
    return deck


def plan_task(task, seed, weights=calibrated_deck.DEFAULT_WEIGHTS):
    padded = planner._padding(task)
    decks = [planner.plan_task(padded, seed), suffix_deck.plan_task(padded, seed)]
    result = pick(padded, decks, weights)
    return result if "." in task["alphabet"] else [w.replace(".", "") for w in result]

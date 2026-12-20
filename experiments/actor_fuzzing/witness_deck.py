"""Synthesize shortest public witnesses against counterfactual destinations."""
from collections import defaultdict, deque
from functools import lru_cache
from random import Random

from goetia import bathin
from . import calibrated_deck, planner, suffix_deck


def shortest_suffix(model, a, b, events, limit=4):
    edges, observe = model["edges"], model["observe"]
    pending, seen = deque([(a, b, "")]), {(a, b)}
    while pending:
        left, right, word = pending.popleft()
        if observe[left] != observe[right]:
            return word
        if len(word) == limit or left == right:
            continue
        for e in events:
            aa, bb = edges[left][e], edges[right][e]
            if (aa, bb) not in seen:
                seen.add((aa, bb))
                pending.append((aa, bb, word + e))
    return None


def plan_task(task, seed):
    padded = planner._padding(task)
    model = padded["model"]
    edges, obs, start = model["edges"], model["observe"], model["start"]
    projections = padded.get("resource_observations") or {}
    resources = padded.get("resources") or {}
    original = planner.plan_task(padded, seed)
    deep = suffix_deck.plan_task(padded, seed)
    events = list(dict.fromkeys(e for e in padded["alphabet"] if e != "."))
    Random(seed).shuffle(events)
    width = bathin.WIDTH
    local = {s: tuple(repr(p[s]) for p in projections.values()) for s in edges}
    states_local, states_visible, slices = defaultdict(list), defaultdict(list), defaultdict(list)
    for s, view in local.items():
        states_visible[repr(obs[s])].append(s)
        states_local[view].append(s)
        for i in range(len(view)):
            slices[i, view[:i] + view[i + 1:]].append(s)

    paths = planner._shortest(model, events, width - 1)
    alternatives = defaultdict(list)
    for at, path in paths.items():
        for e in events:
            nxt = edges[at][e]
            candidate = path + e
            if candidate != paths.get(nxt) and len(alternatives[nxt]) < 2:
                alternatives[nxt].append(candidate)

    @lru_cache(maxsize=30000)
    def suffix(a, b):
        return shortest_suffix(model, a, b, events)

    probes, anchors, risk = {}, defaultdict(set), {}
    for at, prefix in paths.items():
        for e in events:
            good = edges[at][e]
            view = local[good]
            candidates = {"stale": [at], "latent": states_visible[repr(obs[good])]}
            if projections:
                candidates["shared"] = [s for s in states_local[view] if obs[s] != obs[good]]
            for i, peer in enumerate(projections):
                if peer != resources.get(e):
                    candidates[("peer", peer)] = [s for s in slices[i, view[:i]+view[i+1:]]
                                                   if local[s][i] != view[i]]
            for kind, wrongs in candidates.items():
                options = {}
                for bad in tuple(s for s in wrongs if s != good)[:8]:
                    tail = suffix(good, bad)
                    if tail is not None:
                        options.setdefault(tail, None)
                key = at, e, kind
                target = resources.get(e)
                risk[key] = 1 + sum(peer != target and p[at] != p[start]
                                    for peer, p in projections.items())
                for tail in sorted(options, key=len)[:3]:
                    for head in (prefix, *alternatives[at]):
                        word = head + e + tail
                        if len(word) <= width:
                            word = word.ljust(width, ".")
                            probes.setdefault(word, set()).add(key)
                            anchors[key].add((len(head), e, tail))

    (features, baseline) = calibrated_deck.prepare(padded, [original, deep, probes])
    by_trigger = defaultdict(list)
    for key in anchors:
        by_trigger[key[:2]].append(key)
    actual = {}
    for word in features:
        compact = word.replace(".", "")
        at = start
        found = set()
        for i, e in enumerate(compact):
            for key in by_trigger[at, e]:
                if any(compact[i+1:].startswith(tail) for _, _, tail in anchors[key]):
                    found.add(key)
            at = edges[at][e]
        actual[word] = found

    incumbent = set.union(set(), *(actual[w] for w in original))
    def rank(words, reserved):
        keys = set.union(set(), *(actual[w] for w in words))
        mask = 0
        for w in words:
            mask |= features[w][1]
        lost = sum(risk[k] for k in incumbent - keys)
        fresh = sum(risk[k] for k in keys - incumbent)
        return (-lost if reserved else -max(0, lost-2), fresh,
                (mask & baseline[1]).bit_count())

    # Repair conservatively from R1, and also allow one bounded exploratory
    # pack that cannot trade away more than two weighted baseline keys.
    packs = []
    for reserved in (True, False):
        deck = list(original)
        for _ in range(4):
            best, high = None, rank(deck, reserved)
            # Consider high-risk probes first; bounded work on large boards.
            candidates = sorted(probes, key=lambda w: -sum(risk[k] for k in actual[w]))[:350]
            for i in range(len(deck)):
                for w in candidates:
                    if w in deck:
                        continue
                    proposal = deck[:i]+[w]+deck[i+1:]
                    merit = rank(proposal, reserved)
                    if merit > high:
                        best, high = (i, w), merit
            if best is None:
                break
            i, w = best
            deck[i] = w
        packs.append(deck)
    result = max(packs, key=lambda d: rank(d, False))
    return result if "." in task["alphabet"] else [w.replace(".", "") for w in result]

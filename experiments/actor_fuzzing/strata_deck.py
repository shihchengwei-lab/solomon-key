"""Allocate a finite test deck across horizontal and shared-output behaviors."""
from collections import Counter, defaultdict
from random import Random

from goetia import bathin
from . import calibrated_deck, planner, suffix_deck


def plan_task(task, seed):
    padded = planner._padding(task)
    incumbent = planner.plan_task(padded, seed)
    model = padded["model"]
    edges, obs, start = model["edges"], model["observe"], model["start"]
    resources = padded.get("resources") or {}
    projections = padded.get("resource_observations") or {}
    events = list(dict.fromkeys(e for e in padded["alphabet"] if e != "."))
    Random(seed).shuffle(events)
    width = bathin.WIDTH
    if not events:
        return incumbent if "." in task["alphabet"] else [w.replace(".", "") for w in incumbent]
    suffixes = suffix_deck.witnesses(model, events, limit=4)
    suffix_benefit = Counter()
    for bank in suffixes.values():
        for word, alternatives in bank.items():
            suffix_benefit[word] += len(alternatives)
    reusable = [w for w, _ in suffix_benefit.most_common(4)]
    paths = planner._shortest(model, events, width - 2)

    # Discover evidence that the aggregate visible output has more than
    # just local projections: same local state, different full observation.
    groups = defaultdict(list)
    def local(s):
        return tuple(repr(p[s]) for p in projections.values())
    for state in paths:
        groups[local(state)].append(state)

    shared_changed = set()
    for word in paths.values():
        at = start
        for e in word:
            nxt = edges[at][e]
            if projections and local(at) == local(nxt) and obs[at] != obs[nxt]:
                shared_changed.add(nxt)
            at = nxt

    horizontal, shared_yes, shared_no = {}, {}, {}
    for at, prefix in paths.items():
        for e in events:
            nxt, target = edges[at][e], resources.get(e)
            valid = [x for x in reusable if x in suffixes[nxt]]
            if not valid and suffixes[nxt]:
                valid = [next(iter(suffixes[nxt]))]
            base = prefix + e
            for suffix in dict.fromkeys([*valid, ""]):
                word = base + suffix
                if len(word) > width:
                    continue
                word = word.ljust(width, ".")
                if target is not None:
                    peers = (p for p, view in projections.items()
                             if p != target and view[at] != view[start]) if projections else (
                                 p for p in dict.fromkeys(resources.values())
                                 if p != target and any(resources.get(k) == p for k in prefix))
                    for peer in peers:
                        own = projections.get(target)
                        delta = own[at] != own[nxt] if own else at != nxt
                        horizontal.setdefault(word, set()).add((e, peer, delta))
                if not projections or local(at) != local(nxt):
                    continue
                if obs[at] != obs[nxt]:
                    shared_yes.setdefault(word, set()).add((e, repr(obs[at]), repr(obs[nxt])))
                elif at in shared_changed or (
                        obs[at] != obs[start] and any(obs[s] != obs[at] for s in groups[local(at)])):
                    shared_no.setdefault(word, set()).add((e, repr(obs[at]), repr(obs[nxt])))

    masks, _ = calibrated_deck.prepare(padded, [incumbent])
    old = list(dict.fromkeys(incumbent))
    def unique(word):
        combined = (0, 0, 0, 0)
        for other in old:
            if other != word:
                combined = tuple(a | b for a, b in zip(combined, masks[other]))
        return sum((m & ~other).bit_count() for m, other in zip(masks[word][1:], combined[1:]))
    deck = sorted(old, key=lambda w: (unique(w), sum(m.bit_count() for m in masks[w][1:])),
                  reverse=True)[:4]

    def lane(pool, limit):
        seen, operation = set(), set()
        for w in deck:
            if w in pool:
                seen.update(pool[w])
                operation.update(k[0] for k in pool[w])
        for _ in range(limit):
            valid = [w for w in pool if w not in deck and pool[w] - seen]
            if not valid:
                break
            winner = max(valid, key=lambda w: (
                len({k[0] for k in pool[w]} - operation), len(pool[w] - seen),
                len(w.rstrip("."))))
            seen.update(pool[winner])
            operation.update(k[0] for k in pool[winner])
            deck.append(winner)
    lane(horizontal, 5)
    lane(shared_yes, 3)
    lane(shared_no, 2)
    for pool in (shared_yes, shared_no, horizontal):
        lane(pool, bathin.SLOTS - len(deck))
    for w in incumbent:
        if len(deck) == bathin.SLOTS:
            break
        deck.append(w)
    return deck if "." in task["alphabet"] else [w.replace(".", "") for w in deck]

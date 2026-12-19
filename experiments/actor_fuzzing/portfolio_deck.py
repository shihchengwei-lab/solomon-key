"""Pack a single functional probe deck from complementary reference planners."""
from collections import defaultdict
from functools import lru_cache
from random import Random

from goetia import bathin

from . import interaction_deck, planner, suffix_deck


def plan_task(task, seed):
    padded = planner._padding(task)
    model = padded["model"]
    edges, obs, start = model["edges"], model["observe"], model["start"]
    resources = padded.get("resources") or {}
    projections = padded.get("resource_observations") or {}
    actions = padded.get("actions") or {}
    events = list(dict.fromkeys(e for e in padded["alphabet"] if e != "."))
    Random(seed).shuffle(events)
    width = bathin.WIDTH
    original = planner.plan_task(padded, seed)
    if not events:
        return original if "." in task["alphabet"] else [w.replace(".", "") for w in original]
    portfolios = [original, suffix_deck.plan_task(padded, seed),
                  interaction_deck.plan_task(padded, seed)]
    aliases = {s: tuple(t for t in edges if t != s and obs[t] == obs[s]) for s in edges}
    resources_in_order = tuple(dict.fromkeys(resources[e] for e in events if resources.get(e) is not None))
    bits = ({}, {}, {}, {})

    def bit(i, key):
        table = bits[i]
        return table.setdefault(key, 1 << len(table))

    @lru_cache(maxsize=20000)
    def follow(at, tail):
        pending = set(aliases[at])
        for i, event in enumerate(tail):
            at = edges[at][event]
            next_pending, differs = set(), False
            for other in pending:
                nxt = edges[other][event]
                if obs[at] != obs[nxt]:
                    differs = True
                elif at != nxt:
                    next_pending.add(nxt)
            if differs:
                # Just the first observable separating operation, not one
                # key per equal-observation alias that it happened to split.
                return actions.get(event, event), resources.get(event), i == 0
            pending = next_pending
            if not pending:
                break
        return None

    @lru_cache(maxsize=12000)
    def features(word):
        word = word.replace(".", "")
        at, a, b, c, d = start, 0, 0, 0, 0
        prepared = {}
        for i, event in enumerate(word):
            nxt = edges[at][event]
            a |= bit(0, (at, event))
            target = resources.get(event)
            op = actions.get(event, event)
            if target is not None:
                local = projections.get(target)
                ready = local[at] != local[start] if local else target in prepared
                changed = local[at] != local[nxt] if local else at != nxt
                for peer in resources_in_order:
                    if peer == target:
                        continue
                    peer_local = projections.get(peer)
                    peer_ready = peer_local[at] != peer_local[start] if peer_local else peer in prepared
                    if not peer_ready:
                        continue
                    shared_effect = peer_local[at] != peer_local[nxt] if peer_local else None
                    key = (target, peer, op, ready, changed, shared_effect)
                    b |= bit(1, key)
                    tail = word[i + 1:i + 4]
                    for later in tail:
                        if resources.get(later) == peer:
                            d |= bit(3, key + (actions.get(later, later),))
                            break
                if changed:
                    prepared[target] = op
            witness = follow(nxt, word[i + 1:i + 5])
            if witness is not None:
                c |= bit(2, (at, event, witness))
            at = nxt
        return a, b, c, d

    def union(left, right):
        return tuple(a | b for a, b in zip(left, right))

    def aggregate(words):
        masks = (0,) * 4
        for word in words:
            masks = union(masks, features(word))
        return masks

    baseline = aggregate(original)

    def rank(m):
        edges_mask, interactions, sequenced, peer_follow = m
        retained = sum((want & got).bit_count() for want, got in zip(baseline[1:], m[1:]))
        return (edges_mask.bit_count() + 4 * interactions.bit_count()
                + 3 * sequenced.bit_count() + 3 * peer_follow.bit_count() + 2 * retained,
                retained)

    pool = dict.fromkeys(word for deck in portfolios for word in deck)
    tails = suffix_deck.witnesses(model, events, limit=3)
    shortest = planner._shortest(model, events, width - 2)
    for at, prefix in shortest.items():
        for event in events:
            nxt = edges[at][event]
            for tail in ("", *tuple(tails[nxt])[:2]):
                word = prefix + event + tail
                if len(word) <= width:
                    pool.setdefault(word.ljust(width, "."))
    remaining, seen, deck = dict(pool), (0,) * 4, []
    for _ in range(bathin.SLOTS):
        if not remaining:
            remaining = dict(pool)
        winner = max(remaining, key=lambda word: rank(union(seen, features(word))))
        remaining.pop(winner)
        seen = union(seen, features(winner))
        deck.append(winner)
    for _ in range(3):
        best, priority = None, rank(aggregate(deck))
        for slot in range(len(deck)):
            other = aggregate(w for i, w in enumerate(deck) if slot != i)
            for word in pool:
                if word in deck:
                    continue
                candidate = rank(union(other, features(word)))
                if candidate > priority:
                    best, priority = (slot, word), candidate
        if best is None:
            break
        slot, word = best
        deck[slot] = word
    return deck if "." in task["alphabet"] else [word.replace(".", "") for word in deck]

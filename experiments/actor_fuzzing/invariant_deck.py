"""Pack public observable invariants rather than exact wrong-state masks."""
from collections import defaultdict
from functools import lru_cache

from goetia import bathin
from . import calibrated_deck, planner, suffix_deck


def plan_task(task, seed):
    padded = planner._padding(task)
    model = padded["model"]
    edges, observe, start = model["edges"], model["observe"], model["start"]
    local = padded.get("resource_observations") or {}
    resources, actions = padded.get("resources") or {}, padded.get("actions") or {}
    original = planner.plan_task(padded, seed)
    deep = suffix_deck.plan_task(padded, seed)
    features, _ = calibrated_deck.prepare(padded, [original, deep])
    pools = tuple(features)
    ids = ({}, {}, {})
    targets = tuple(dict.fromkeys(resources.values()))
    local_signature = {s: tuple(repr(p[s]) for p in local.values()) for s in edges}
    observations = defaultdict(set)
    for s in edges:
        observations[local_signature[s]].add(repr(observe[s]))

    def bit(i, key):
        m = ids[i]
        return m.setdefault(key, 1 << len(m))

    @lru_cache(maxsize=10000)
    def claims(word):
        at, horizontal, shared, delayed = start, 0, 0, 0
        ready = set()
        compact = word.replace(".", "")
        for i,e in enumerate(compact):
            nxt = edges[at][e]
            tag = resources.get(e)
            op = actions.get(e,e)
            target_ready = (local[tag][at] != local[tag][start]) if tag in local else tag in ready
            own = (local[tag][at] != local[tag][nxt]) if tag in local else at != nxt
            if local and local_signature[at] == local_signature[nxt]:
                changes = observe[at] != observe[nxt]
                shared_context = (len(observations[local_signature[at]]) > 1
                                  and observe[at] != observe[start])
                if changes or shared_context:
                    shared |= bit(1,(op, tag if tag in local else None, changes, shared_context))
            if tag is not None:
                for peer in targets:
                    peer_field = local.get(peer)
                    peer_ready = peer_field[at] != peer_field[start] if peer_field else peer in ready
                    if peer == tag or not peer_ready:
                        continue
                    peer_change = peer_field[at] != peer_field[nxt] if peer_field else None
                    # Keep directional identity only for observable projections.
                    pair = (tag,peer) if tag in local and peer in local else (None,None)
                    contrast = (op,pair,target_ready,own,peer_change)
                    horizontal |= bit(0,contrast)
                    state = nxt
                    for later in compact[i+1:i+5]:
                        after = edges[state][later]
                        if resources.get(later) == peer:
                            outcome = (peer_field[state]!=peer_field[after] if peer_field else None,
                                       observe[state]!=observe[after])
                            delayed |= bit(2,(contrast,actions.get(later,later),outcome))
                            break
                        state = after
                if own:
                    ready.add(tag)
            at = nxt
        return horizontal, shared, delayed, features[word][0]

    def merge(left,right):
        return tuple(a|b for a,b in zip(left,right))

    def fold(words):
        mask = (0,)*4
        for w in words:
            mask = merge(mask,claims(w))
        return mask

    baseline = fold(original)
    def rank(mask):
        lost=sum((a & ~b).bit_count() for a,b in zip(baseline[:3],mask[:3]))
        return (-lost, sum(w*m.bit_count() for w,m in zip((3,6,5),mask)),
                mask[3].bit_count())

    def improve(initial):
        deck=list(initial)
        for _ in range(5):
            best, high=None, rank(fold(deck))
            for i in range(len(deck)):
                other=fold(deck[:i]+deck[i+1:])
                for word in pools:
                    if word in deck:
                        continue
                    candidate=rank(merge(other,claims(word)))
                    if candidate>high:
                        best,high=(i,word),candidate
            if best is None:
                break
            i,word=best
            deck[i]=word
        return deck
    chosen=max([improve(deep),improve(original)], key=lambda d:rank(fold(d)))
    return chosen if "." in task["alphabet"] else [w.replace(".", "") for w in chosen]

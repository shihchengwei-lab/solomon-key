"""Select traces by completed contrast obligations on the same R11 pool."""
from collections import defaultdict

from . import calibrated_deck, planner, suffix_deck


def obligations(task, words):
    model = planner._padding(task)["model"]
    edges, observe, start = model["edges"], model["observe"], model["start"]
    resources = task.get("resources") or {}
    local = task.get("resource_observations") or {}
    actions = task.get("actions") or {}
    ids, partitions, masks = {}, defaultdict(int), {}
    for word in words:
        state, mask = start, 0
        compact = word.replace(".", "")
        history = set()
        for index, e in enumerate(compact):
            nxt = edges[state][e]
            target = resources.get(e)
            op = actions.get(e, e)
            groups = []
            for peer, proj in local.items():
                if peer == target or proj[state] == proj[start]:
                    continue
                peer_context = repr(proj[state])
                groups.append((("peer", e, target, peer, peer_context), proj[state] != proj[nxt]))
                own = local.get(target)
                if own:
                    groups.append((("own", e, target, peer, peer_context), own[state] != own[nxt]))
                before = nxt
                for later in compact[index + 1:index + 4]:
                    after = edges[before][later]
                    if resources.get(later) == peer:
                        groups.append((("follow", e, peer, peer_context, later),
                                       proj[before] != proj[after]))
                        break
                    before = after
            if not local and target is not None:
                for peer in dict.fromkeys(resources.values()):
                    if peer == target or peer not in history:
                        continue
                    groups.append((("context", e, target, peer), state != nxt))
            if not resources:
                groups.append(((e, target, op), observe[state] != observe[nxt]))
            if target is not None and state != nxt:
                history.add(target)
            for key, changes in groups:
                token = key, changes
                idx = ids.setdefault(token, 1 << len(ids))
                partitions[key] |= idx
                mask |= idx
            state = nxt
        masks[word] = mask
    # Each obligation has a genuinely observed stable side and changed side.
    return masks, tuple(m for m in partitions.values() if m.bit_count() == 2)


def pick(task, decks, weights):
    prepared = calibrated_deck.prepare(task, decks)
    features, baseline = prepared
    masks, pairs = obligations(task, features)
    deck = calibrated_deck.pick(prepared, weights)
    if not pairs:
        return deck

    def summary(words):
        merged = (0, 0, 0, 0, 0)
        for w in words:
            merged = tuple(a | b for a, b in zip(merged, (*features[w], masks[w])))
        return merged

    def rank(row):
        *evidence, concrete = row
        completed = sum((mask & concrete) == mask for mask in pairs)
        retained = sum((a & b).bit_count() for a, b in zip(evidence[1:], baseline[1:]))
        quality = sum(w * x.bit_count() for w, x in zip(weights, evidence))
        return completed, retained * weights[4] + quality

    for _ in range(4):
        best, high = None, rank(summary(deck))
        for slot in range(len(deck)):
            without = summary(w for i, w in enumerate(deck) if i != slot)
            for w in features:
                if w in deck:
                    continue
                row = tuple(a | b for a, b in zip(without, (*features[w], masks[w])))
                score = rank(row)
                if score > high:
                    best, high = (slot, w), score
        if best is None:
            break
        slot, word = best
        deck[slot] = word
    return deck


def plan_task(task, seed, weights=calibrated_deck.DEFAULT_WEIGHTS):
    padded = planner._padding(task)
    deck = pick(padded, [planner.plan_task(padded, seed),
                         suffix_deck.plan_task(padded, seed)], weights)
    return deck if "." in task["alphabet"] else [w.replace(".", "") for w in deck]

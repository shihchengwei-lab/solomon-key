"""Pack traces against contract-author-supplied public functional obligations."""
from random import Random
from goetia import bathin

from . import calibrated_deck, planner, suffix_deck


def _rules(task):
    result, seen = [], set()
    for item in task.get("functional_obligations", ()):
        key = item["id"]
        if not isinstance(key, str) or not key or key in seen:
            raise ValueError("obligation IDs must be distinct nonempty strings")
        seen.add(key)
        filters = [None if item.get(k) is None else frozenset(item[k])
                   for k in ("before", "events", "after", "follow_events")]
        effect = item.get("follow_effect")
        if effect not in (None, "change", "stable"):
            raise ValueError("follow_effect must be change or stable")
        if effect is not None and filters[3] is None:
            raise ValueError("follow_effect requires follow_events")
        result.append((key, *filters, effect))
    return result


def plan_task(task, seed):
    padded = planner._padding(task)
    model = padded["model"]
    edges, observe, start = model["edges"], model["observe"], model["start"]
    original = planner.plan_task(padded, seed)
    deep = suffix_deck.plan_task(padded, seed)
    rules = _rules(padded)
    def output(deck):
        return deck if "." in task["alphabet"] else [w.replace(".", "") for w in deck]
    if not rules:
        return output(deep)
    events = list(dict.fromkeys(e for e in padded["alphabet"] if e != "."))
    Random(seed).shuffle(events)
    width = bathin.WIDTH

    def follow_matches(nxt, f, follow, effect):
        if follow is None:
            return True
        if f is None or f not in follow:
            return False
        changed = observe[nxt] != observe[edges[nxt][f]]
        return effect is None or changed == (effect == "change")

    criteria = {}
    for at, row in edges.items():
        for e in events:
            nxt = row[e]
            criteria[at, e] = [(key, follow, effect) for key, before, evs, after, follow, effect in rules
                if (before is None or at in before) and (evs is None or e in evs)
                and (after is None or nxt in after)]

    paths = planner._shortest(model, events, width - 1)
    shortcuts = {s: [w] for s, w in paths.items()}
    for at, prefix in paths.items():
        for e in events:
            nxt = edges[at][e]
            word = prefix + e
            if nxt in shortcuts and word not in shortcuts[nxt] and len(shortcuts[nxt]) < 3:
                shortcuts[nxt].append(word)
    probes = {}
    for at, prefixes in shortcuts.items():
        for e in events:
            nxt = edges[at][e]
            for key, follow, effect in criteria[at, e]:
                endings = [""] if follow is None else [
                    f for f in events if follow_matches(nxt,f,follow,effect)]
                for prefix in prefixes:
                    for tail in endings:
                        word = prefix + e + tail
                        if len(word) <= width:
                            probes.setdefault(word.ljust(width, "."))

    features, baseline = calibrated_deck.prepare(padded, [original, deep, probes])
    covers = {}
    for word in features:
        at, hit, detail = start, set(), set()
        compact = word.replace(".", "")
        for index, e in enumerate(compact):
            nxt = edges[at][e]
            f = compact[index + 1] if index+1 < len(compact) else None
            for key, follow, effect in criteria[at, e]:
                if follow_matches(nxt, f, follow, effect):
                    hit.add(key)
                    detail.add((key, e, f if follow is not None else None))
            at = nxt
        covers[word] = hit, detail

    def fold(words):
        hits, details, contrast, real = set(), set(), 0, 0
        for w in words:
            h, d = covers[w]
            hits.update(h)
            details.update(d)
            contrast |= features[w][1]
            real |= features[w][0]
        return hits, details, contrast, real

    must = fold(original)[0]
    def rank(row):
        hits, details, contrast, real = row
        return (-len(must-hits), len(hits), len(details),
                (contrast & baseline[1]).bit_count(), real.bit_count())

    # Repair R6 first; R1 stays as feasible fallback if repairs cannot
    # retain its contract-obligation coverage or add better behavior.
    deck = list(deep)
    for _ in range(5):
        best, high = None, rank(fold(deck))
        for i in range(len(deck)):
            h, d, c, r = fold(deck[:i] + deck[i+1:])
            for w, (hit, detail) in covers.items():
                if w in deck:
                    continue
                merit = rank((h | hit, d | detail, c | features[w][1], r | features[w][0]))
                if merit > high:
                    best, high = (i, w), merit
        if best is None:
            break
        i, w = best
        deck[i] = w
    return output(max([deck, original], key=lambda d: rank(fold(d))))

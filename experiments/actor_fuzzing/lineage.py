"""Actor/resource lineage probes for ordinary functional state machines."""
from collections import defaultdict
from random import Random

from goetia import bathin

MIN_SWITCHES = 3
BEAM = 6


def schema(task):
    actors = task.get("actors") or {}
    resources = task.get("resources") or {}
    actions = task.get("actions") or {}
    by_resource = defaultdict(list)
    for event in task["alphabet"]:
        if event != "." and actors.get(event) is not None and resources.get(event) is not None:
            by_resource[resources[event]].append(event)
    usable = {res: tuple(events) for res, events in by_resource.items()
              if len({actors[e] for e in events}) >= 2}
    tags = {e: (actors[e], res, actions.get(e, "*"))
            for res, events in usable.items() for e in events}
    return tags, usable


def trace(task, tags, word):
    """Actor changes on effective events are a lineage proxy, not ownership proof."""
    model = task["model"]
    state, edges, observe = model["start"], model["edges"], model["observe"]
    last_actor, counts = {}, defaultdict(int)
    walked, deep, same, cross, outcomes = set(), set(), set(), set(), set()
    for event in word:
        nxt = edges[state][event]
        if event != ".":
            walked.add((state, event))
        if event in tags:
            actor, resource, action = tags[event]
            last = last_actor.get(resource)
            effective = nxt != state
            switch = last is not None and last != actor
            follow_up = counts[resource] >= MIN_SWITCHES
            if effective:
                counts[resource] += switch
                last_actor[resource] = actor
            if counts[resource] >= MIN_SWITCHES:
                context = resource, state, last, action
                deep.add((resource, actor, action, effective, follow_up))
                (cross if switch else same).add(context)
                outcomes.add((context, switch, observe[nxt] != observe[state]))
        state = nxt
    return state, last_actor, dict(counts), (walked, deep, same, cross, outcomes)


def plan_task(task, seed):
    """Keep all incumbent real edges and repack no more than four traces."""
    from . import planner

    tags, by_resource = schema(task)
    if not tags:
        return planner.plan_task(task, seed)
    padded = planner._padding(task)
    incumbent = bathin.plan_task(padded, seed, engine="python")
    width = bathin.WIDTH
    events = [e for e in padded["alphabet"] if e != "."]
    Random(seed).shuffle(events)
    model = padded["model"]
    edges = model["edges"]
    cache = {}

    def describe(word):
        if word not in cache:
            cache[word] = trace(padded, tags, word)
        return cache[word]

    def fold(rows):
        accum = tuple(set() for _ in range(5))
        for row in rows:
            for a, b in zip(accum, row):
                a.update(b)
        return accum

    def merit(row):
        covered, deep, same, cross, outcomes = row
        return len(deep) * 6 + len(same & cross) * 5 + len(outcomes), len(covered)

    original_rows = [describe(word)[-1] for word in incumbent]
    baseline = fold(original_rows)
    baseline_edges = baseline[0]
    prefixes = set(planner._shortest(model, events, width - 1).values())
    for word in incumbent:
        compact = word.replace(".", "")
        prefixes.update(compact[:i] for i in range(len(compact) + 1))

    # Revisit states when actor history differs; reaching the same state is
    # not a reason to discard a route with a deeper lineage.
    pool = {}
    order = {event: i for i, event in enumerate(events)}
    for resource, allowed in by_resource.items():
        allowed = sorted(allowed, key=order.__getitem__)
        for prefix in sorted(prefixes, key=lambda x: (len(x), x)):
            beam = [prefix]
            for _ in range(width - len(prefix)):
                choices = []
                for head in beam:
                    for event in allowed:
                        word = head + event
                        state, last, counts, row = describe(word)
                        depth = min(counts.get(resource, 0), MIN_SWITCHES + 1)
                        novelty = len(row[1] - baseline[1]) * 6 + len(row[4] - baseline[4])
                        key = state, last.get(resource), depth, event
                        choices.append(((depth, novelty, len(row[0])), key, word))
                seen, beam = set(), []
                for _, key, word in sorted(choices, key=lambda row: row[0], reverse=True):
                    if key not in seen:
                        seen.add(key)
                        beam.append(word)
                        if len(beam) == BEAM:
                            break
                for word in beam:
                    row = describe(word)[-1]
                    if row[1]:
                        pool[word.ljust(width, ".")] = row

    result, rows = list(incumbent), list(original_rows)
    remaining = set(range(len(result)))
    for _ in range(planner.MAX_REPLACEMENTS):
        best, high = None, merit(fold(rows))
        for slot in sorted(remaining):
            other = fold(row for i, row in enumerate(rows) if i != slot)
            required = baseline_edges - other[0]
            for word, row in pool.items():
                if word in result or not required <= row[0]:
                    continue
                rank = merit(tuple(a | b for a, b in zip(other, row)))
                if rank > high:
                    best, high = (slot, word, row), rank
        if best is None:
            break
        slot, word, row = best
        result[slot], rows[slot] = word, row
        remaining.remove(slot)
    return result if "." in task["alphabet"] else [word.replace(".", "") for word in result]


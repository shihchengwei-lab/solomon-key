"""Experimental Furcas planner: look for facts an event must leave unchanged."""

import json
from collections import defaultdict, deque
from itertools import combinations
from random import Random

from goetia import bathin

PROBES = 4


def _fields(value):
    """Interpret JSON arrays/maps as fields; an opaque observation is one field."""
    if isinstance(value, str):
        try:
            decoded = json.loads(value)
            if isinstance(decoded, (list, dict)):
                value = decoded
        except (ValueError, TypeError):
            pass
    if isinstance(value, dict):
        return value
    if isinstance(value, (list, tuple)):
        return dict(enumerate(value))
    return {0: value}


def _pairs(edges, state, word):
    for event in word:
        yield state, event
        state = edges[state][event]


def _shortest(edges, state, events, limit):
    paths = {state: ""}
    queue = deque([state])
    while queue:
        here = queue.popleft()
        word = paths[here]
        if len(word) == limit:
            continue
        for event in events:
            nxt = edges[here][event]
            if nxt not in paths:
                paths[nxt] = word + event
                queue.append(nxt)
    return paths


def _obligations(edges, observe, events, paths):
    """A field is interesting only if that event changes it in some context."""
    fields = {s: _fields(observe[s]) for s in observe}
    changes = {}
    can_change = defaultdict(set)
    for state in paths:
        for event in events:
            before, after = fields[state], fields[edges[state][event]]
            missing = object()
            shared = before.keys() & after.keys()
            changed = {k for k in before.keys() | after.keys()
                       if before.get(k, missing) != after.get(k, missing)}
            can_change[event].update(changed)
            changes[state, event] = shared - changed, bool(changed)
    weights = {}
    for (state, event), (stable, changed) in changes.items():
        for field in stable & can_change[event]:
            # Blocked actions and partial updates are different test obligations.
            weights[state, event, field] = 2 if not changed else 1
    return weights





def _boundaries(edges, observe, events, paths):
    """For an action, find neighboring contexts that differ in its field effect."""
    from itertools import pairwise

    fields = {state: _fields(observe[state]) for state in observe}
    groups = defaultdict(list)
    for state, prefix in paths.items():
        if len(prefix) >= bathin.WIDTH:
            continue
        before = fields[state]
        for guard in before:
            fingerprint = tuple(sorted((repr(k), repr(v)) for k, v in before.items() if k != guard))
            groups[guard, fingerprint].append((before[guard], state))

    def effect(before, after):
        if type(before) is type(after) and after == before:
            return ("stays",)
        if type(before) in (int, float) and type(after) in (int, float):
            return ("delta", after - before)
        return ("changes", type(after).__name__, repr(after))

    marks = defaultdict(set)
    for (guard, _), items in groups.items():
        if len(items) < 2:
            continue
        if all(type(value) in (int, float) for value, _ in items):
            pairs = pairwise(sorted(items, key=lambda item: item[0]))
        else:
            pairs = combinations(items, 2)
        for (left_value, left), (right_value, right) in pairs:
            if type(left_value) is type(right_value) and left_value == right_value:
                continue
            for event in events:
                a, b = fields[edges[left][event]], fields[edges[right][event]]
                for field in fields[left].keys() & fields[right].keys() & a.keys() & b.keys():
                    left_effect = effect(fields[left][field], a[field])
                    right_effect = effect(fields[right][field], b[field])
                    if left_effect == right_effect:
                        continue
                    # Credit each direction once, even if many unrelated facts
                    # differ. Preserve the actual reference edge separately.
                    marks[left, event].add((event, field, guard, left_effect[0], right_effect[0]))
                    marks[right, event].add((event, field, guard, right_effect[0], left_effect[0]))
    return marks


def _public_contrasts(model):
    """Construct functional alternatives indistinguishable on their first step."""
    groups = defaultdict(list)
    observe = model["observe"]
    for state, value in observe.items():
        groups[json.dumps(value, sort_keys=True)].append(state)
    by_target = {}
    for group in groups.values():
        for state in group:
            by_target[state] = tuple(other for other in group if other != state)
    idle = all(row.get(".") == state for state, row in model["edges"].items())
    return {(state, event): by_target[nxt]
            for state, row in model["edges"].items()
            for event, nxt in row.items() if (event != "." or not idle) and by_target.get(nxt)}


def _delayed_hits(model, alternatives, word):
    """Return contrasts revealed by the observations along one functional trace."""
    edges, observe = model["edges"], model["observe"]
    expected = [model["start"]]
    for event in word:
        expected.append(edges[expected[-1]][event])
    hits, tried = set(), set()
    for i, event in enumerate(word):
        pair = expected[i], event
        for alternate in alternatives.get(pair, ()):
            key = (*pair, alternate)
            if key in hits or key in tried:
                continue
            tried.add(key)
            actual = alternate
            for j in range(i + 1, len(word)):
                e = word[j]
                actual = alternate if (actual, e) == pair else edges[actual][e]
                if observe[actual] != observe[expected[j + 1]]:
                    hits.add(key)
                    break
                if actual == expected[j + 1]:
                    # Future activations are not new contrasts. Evaluate those
                    # directly if this occurrence did not distinguish.
                    tried.remove(key)
                    break
    return hits


def _distinguish(model, pair, alternate, events, room):
    """Find a shortest word separating one public contrast from the reference."""
    edges, observe = model["edges"], model["observe"]
    initial = edges[pair[0]][pair[1]], alternate
    queue = deque([(initial, "")])
    seen = {initial}
    while queue:
        (expected, actual), prefix = queue.popleft()
        if observe[expected] != observe[actual]:
            return prefix
        if expected == actual or len(prefix) >= room:
            continue
        for event in events:
            nxt = edges[expected][event], (alternate if (actual, event) == pair else edges[actual][event])
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, prefix + event))
    return None


def plan_task(task, seed):
    """Losslessly repack up to four traces, individually or in pairs."""
    incumbent = bathin.plan_task(task, seed, engine="python")
    model = task["model"]
    start, edges, observe = model["start"], model["edges"], model["observe"]
    idle = "." in task["alphabet"] and all(row.get(".") == state for state, row in edges.items())
    events = list(dict.fromkeys(e for e in task["alphabet"] if e != "." or not idle))
    if not events:
        return incumbent
    Random(seed).shuffle(events)
    width = bathin.WIDTH
    padding = "." if idle else events[0]
    reachable = _shortest(edges, start, events, width)
    obligations = _obligations(edges, observe, events, reachable)
    boundaries = _boundaries(edges, observe, events, reachable)

    # A bit per reference edge and extra bits for distinct test obligations.
    field_values = {state: _fields(observe[state]) for state in observe}
    changed_cache = {}
    guard_ids = {}

    def changes(state, event):
        pair = state, event
        if pair not in changed_cache:
            before, after = field_values[state], field_values[edges[state][event]]
            missing = object()
            changed_cache[pair] = {key for key in before.keys() | after.keys()
                                   if before.get(key, missing) != after.get(key, missing)}
        return changed_cache[pair]

    def witness(state, field, room):
        """Find a suffix ending at the next event that touches field."""
        if room <= 0:
            return ""
        paths = _shortest(edges, state, events, room - 1)
        for location, prefix in paths.items():
            for event in events:
                if field in changes(location, event):
                    return prefix + event
        return ""

    def guard_bit(mark):
        event, field, guard, here, there = mark
        comparison = event, field, guard, there if here == "stays" else here
        return guard_ids.setdefault(comparison, 1 << len(guard_ids))

    alternatives = _public_contrasts(model)
    hard_ids = {}

    def hard(kind, key):
        label = (kind, key)
        if label not in hard_ids:
            hard_ids[label] = 1 << len(hard_ids)
        return hard_ids[label]

    edge_ids = {}
    scores = defaultdict(lambda: 1)
    atoms = {}
    score_offset = 0
    for (state, event, _), weight in obligations.items():
        scores[state, event] += weight
    for state, prefix in reachable.items():
        if len(prefix) < width:
            for event in events:
                scores[state, event] += min(4, len(prefix) // 2)

    def atom(key, size):
        nonlocal score_offset
        if key not in atoms:
            atoms[key] = ((1 << size) - 1) << score_offset
            score_offset += size
        return atoms[key]

    def masks(word):
        if idle:
            word = word.replace(".", "")
        pairs = score = stable = changed = 0
        later = set()
        for pair in reversed(list(_pairs(edges, start, word))):
            for mark in sorted(boundaries.get(pair, ()), key=repr):
                _, field, _, here, there = mark
                if here == "stays" and field in later:
                    stable |= guard_bit(mark)
                    score |= atom(("witness", mark[:3]), 8)
                elif there == "stays" and here != "stays":
                    changed |= guard_bit(mark)
            later.update(changes(*pair))
            if pair not in edge_ids:
                value = atom(("edge", pair), scores[pair])
                for mark in sorted(boundaries.get(pair, ()), key=repr):
                    value |= atom(("boundary", mark), 12)
                edge_ids[pair] = (hard("edge", pair), value)
            edge, weight = edge_ids[pair]
            pairs |= edge
            score |= weight
        for contrast in sorted(_delayed_hits(model, alternatives, word), key=repr):
            pairs |= hard("contrast", contrast)
            score |= atom(("contrast", contrast), 32)
        return pairs, score, stable, changed

    def combine(rows):
        cover = value = stable = changed = 0
        for mask, weight, guard_stable, guard_changed in rows:
            cover |= mask
            value |= weight
            stable |= guard_stable
            changed |= guard_changed
        return cover, value, stable, changed

    def merit(value, stable, changed):
        return value.bit_count() + 18 * (stable & changed).bit_count()

    raw = [masks(word) for word in incumbent]
    base = combine(raw)[0]
    def fill(prefix, offset=0):
        word, current = prefix, start
        for event in prefix:
            current = edges[current][event]
        seen = set(_pairs(edges, start, word))
        ordered = events[offset:] + events[:offset]
        while len(word) < width:
            paths = _shortest(edges, current, ordered, width - len(word) - 1)
            pick, best = None, 0
            for state, route in paths.items():
                for event in ordered:
                    pair = state, event
                    if pair in seen or (pair in edge_ids and base & edge_ids[pair][0]):
                        continue
                    rank = (scores[pair] + 4 * len(boundaries.get(pair, ()))) / (len(route) + 1)
                    if rank > best:
                        pick, best = (route, state, event), rank
            if pick is None:
                break
            route, state, event = pick
            word += route + event
            current = edges[state][event]
            seen.update(_pairs(edges, start, word))
        return word.ljust(width, padding)

    pool = {}
    def add(word):
        if word not in pool:
            pool[word] = masks(word)

    def append_witness(prefix, state, event):
        if len(prefix) >= width:
            return
        for field in sorted({mark[1] for mark in boundaries.get((state, event), ())
                             if mark[3] == "stays"}, key=repr):
            tail = witness(edges[state][event], field, width - len(prefix))
            if tail:
                add((prefix + tail).ljust(width, padding))
                # Keep a suffix witness and spend its spare steps.
                add(fill(prefix + tail))

    def add_loops(compressed):
        """Insert a short walk that returns to its starting state and keeps the suffix."""
        spare = width - len(compressed)
        if spare <= 0:
            return
        state = start
        for i in range(len(compressed) + 1):
            for event in events:
                target = edges[state][event]
                paths = _shortest(edges, target, events, min(3, spare - 1))
                if state in paths:
                    loop = event + paths[state]
                    joined = compressed[:i] + loop + compressed[i:]
                    add(joined.ljust(width, padding))
                    add(fill(joined))
            if i < len(compressed):
                state = edges[state][compressed[i]]

    def add_diagnostics(prefix, state, event):
        room = width - len(prefix)
        pair = state, event
        if room:
            for alternate in alternatives.get(pair, ()):
                suffix = _distinguish(model, pair, alternate, events, room)
                if suffix:
                    add((prefix + suffix).ljust(width, padding))
                    add(fill(prefix + suffix))

    for word in incumbent:
        add(word)
        if idle and "." in word:
            compressed = word.replace(".", "")
            add(fill(compressed))
            add_loops(compressed)
            state = start
            for i, event in enumerate(compressed, 1):
                add_diagnostics(compressed[:i], state, event)
                append_witness(compressed[:i], state, event)
                state = edges[state][event]
        state = start
        for i in range(width):
            for event in events:
                # Preserve everything through the common prefix, then branch.
                branch = word[:i] + event
                add(branch + word[i + 1:])
                add(fill(branch))
                append_witness(branch, state, event)
            state = edges[state][word[i]]

    for state, prefix in reachable.items():
        if len(prefix) >= width:
            continue
        for event in events:
            pair = state, event
            word = prefix + event
            add_diagnostics(word, state, event)
            if scores[state, event] <= 1 and pair not in boundaries:
                continue
            add(word.ljust(width, padding))
            add(fill(word))
            append_witness(word, state, event)

    result = list(incumbent)
    remaining = set(range(len(incumbent)))
    left = PROBES
    while left:
        current = [pool[word] for word in result]
        old_merit = merit(*combine(current)[1:])
        best = None
        rank = (0, 0)
        for n in range(1, min(2, left) + 1):
            for slots in combinations(sorted(remaining), n):
                other, other_value, other_stable, other_changed = combine(row for i, row in enumerate(current) if i not in slots)
                required = base & ~other
                old_words = {result[i] for i in slots}
                def entry(word):
                    edge, value, stable, changed = pool[word]
                    return word, edge & required, value & ~other_value, stable, changed
                step_pool = [entry(word) for word in pool if word not in result or word in old_words]
                step_pool.sort(key=lambda row: (
                    row[1].bit_count(), merit(row[2], other_stable | row[3], other_changed | row[4])
                ), reverse=True)
                if n == 1:
                    options = ((a[0:1], a[2], a[3], a[4]) for a in step_pool if a[1] == required)
                else:
                    # Bound search while retaining choices that can carry more
                    # unique baseline edges and complementary novel coverage.
                    pool2 = step_pool[:36]
                    for i in slots:
                        word = result[i]
                        candidate = entry(word)
                        if candidate not in pool2:
                            pool2.append(candidate)
                    options = (((a[0], b[0]), a[2] | b[2], a[3] | b[3], a[4] | b[4])
                               for a, b in combinations(pool2, 2) if a[1] | b[1] == required)
                for words, coverage, stable, changed in options:
                    net = merit(other_value | coverage, other_stable | stable,
                                other_changed | changed) - old_merit
                    if (net, -n) > rank:
                        rank, best = (net, -n), (slots, words)
        if best is None:
            break
        slots, words = best
        for slot, word in zip(slots, words):
            result[slot] = word
            remaining.remove(slot)
        left -= len(slots)
    return result


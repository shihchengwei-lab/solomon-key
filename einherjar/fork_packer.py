"""Plan pairs before filling the deck rather than trying to free old slots."""
from itertools import combinations

from einherjar.deep_rehearsal import catalog
from einherjar.transfer import SLOTS, WIDTH


def pack_deck(start, alphabet, step, incumbent, retain, pair_rounds, power):
    events = tuple(c for c in alphabet if c != ".")
    routes, graph = catalog(start, events, step)
    edge_weight = {(s, e): (len(routes[s]) + 1) ** power
                   for s, row in graph.items() for e in row}

    def follow(trace):
        s, seen = start, set()
        for e in trace:
            if e != ".":
                seen.add((s, e))
                s = step(s, e)
        return s, seen

    def complete(prefix, have):
        s, own = follow(prefix)
        while len(prefix) < WIDTH:
            row = graph.get(s, {})
            if not row:
                break
            covered = have | own
            def key(e):
                n = row[e]
                direct = edge_weight[s, e] if (s, e) not in covered else 0
                nearby = max((edge_weight[n, f] for f in graph.get(n, ())
                              if (n, f) not in covered and (n, f) != (s, e)), default=0)
                return direct * 3 + nearby, n != s
            e = max(row, key=key)
            if key(e)[0] == 0:
                break
            own.add((s, e))
            prefix += e
            s = row[e]
        return prefix.ljust(WIDTH, "."), own

    def utility(edges, have):
        gained = edges - have
        return sum(edge_weight[x] for x in gained), len(gained)

    selected, unchosen, have, report = [], list(incumbent), set(), []
    for _ in range(retain):
        idx = max(range(len(unchosen)), key=lambda i: utility(follow(unchosen[i])[1], have))
        trace = unchosen.pop(idx)
        selected.append(trace)
        have |= follow(trace)[1]

    edges = [(s, e) for s, row in graph.items() for e in row]
    forks = [(routes[s] + a, routes[s] + b) for s, row in graph.items()
             for a, b in combinations(row, 2) if row[a] != row[b]]
    for _ in range(pair_rounds):
        if len(selected) > SLOTS - 2:
            break
        best, choice = (0, 0), None
        for p, q in forks:
            left, seen = complete(p, have)
            right, other = complete(q, have | seen)
            val = utility(seen | other, have)
            if val > best:
                best, choice = val, (p[:-1], left, right, seen | other)
        if choice is None:
            break
        prefix, left, right, gained = choice
        selected.extend((left, right))
        have |= gained
        report.append({"prefix": prefix, "paired": (left, right), "new_edges": best[1]})

    while len(selected) < SLOTS:
        missing = [p for p in edges if p not in have]
        if not missing:
            selected.append(unchosen.pop(0) if unchosen else "." * WIDTH)
            continue
        best, choice = (0, 0), None
        for s, e in missing:
            trace, seen = complete(routes[s] + e, have)
            val = utility(seen, have)
            if val > best:
                best, choice = val, (trace, seen)
        trace, seen = choice
        selected.append(trace)
        have |= seen
    return tuple(selected), report

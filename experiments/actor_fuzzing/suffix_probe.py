"""Rank equal-budget continuations from an already fixed public prefix."""
from fractions import Fraction


def rank_options(task, prefix, options):
    """Return best-first options; pre-existing differences are already detected."""
    model = task["model"]
    edges, obs, state = model["edges"], model["observe"], model["start"]
    before, target = state, None
    resources = task.get("resources") or {}
    local = task.get("resource_observations") or {}
    for e in prefix:
        if e == ".":
            continue
        before, state = state, edges[state][e]
        target = resources.get(e)
    candidates = {}
    for s in edges:
        if s == state:
            continue
        diff = tuple(p for p, m in local.items() if m[s] != m[state])
        if len(diff) == 1 and diff[0] != target:
            weight = 7
        elif not diff:
            weight = 5 if obs[s] == obs[state] else 4
        elif obs[s] == obs[state]:
            weight = 3
        else:
            weight = 1
        if s == before:
            weight += 2
        if obs[s] == obs[state]:
            candidates[s] = weight

    def score(word):
        clean, pending = state, dict(candidates)
        weighted, raw = Fraction(0), 0
        visible = 0
        visited = set()
        for i,e in enumerate(word.replace(".", ""),start=1):
            visited.add((clean,e))
            new = edges[clean][e]
            visible += obs[clean] != obs[new]
            clean = new
            nxt = {}
            for previous,w in pending.items():
                alt = edges[previous][e]
                if obs[alt] != obs[clean]:
                    weighted += Fraction(w,i)
                    raw += w
                elif alt != clean:
                    nxt[alt] = nxt.get(alt,0) + w
            pending = nxt
        # The denominator is constant for this fixed prefix; scoring by
        # weighted sum is equivalent to a weighted separating fraction.
        return weighted, raw, visible, len(visited)
    return sorted(dict.fromkeys(options),key=score,reverse=True)


def rank(task,prefix,options):
    return next(iter(rank_options(task,prefix,options)),None)

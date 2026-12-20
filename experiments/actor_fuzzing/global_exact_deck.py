"""Exact wrong-destination coverage for synthetic finite state tables."""
from collections import deque
from functools import lru_cache
from random import Random

from goetia import bathin
from . import planner, suffix_deck


def advance(edges, state, e, fault):
    source, event, wrong = fault
    return wrong if state == source and e == event else edges[state][e]


def detects(model, word, fault):
    edges, obs = model["edges"], model["observe"]
    good = altered = model["start"]
    for e in word:
        good = edges[good][e]
        altered = advance(edges, altered, e, fault)
        if obs[good] != obs[altered]:
            return True
    return False


def shortest_tail(model, a, b, fault, events, limit=4):
    edges, obs = model["edges"], model["observe"]
    todo, seen = deque([(a,b,"")]), {(a,b)}
    while todo:
        left, right, name = todo.popleft()
        if obs[left] != obs[right]:
            return name
        if len(name) == limit:
            continue
        for event in events:
            nxt = edges[left][event], advance(edges,right,event,fault)
            if nxt not in seen:
                seen.add(nxt)
                todo.append((*nxt, name + event))
    return None


def _pack(task, seed):
    padded = planner._padding(task)
    incumbent = planner.plan_task(padded, seed)
    model = padded["model"]
    edges, obs, start = model["edges"], model["observe"], model["start"]
    events = list(dict.fromkeys(e for e in padded["alphabet"] if e != "."))
    Random(seed).shuffle(events)
    width = bathin.WIDTH
    states = tuple(edges)
    if not events:
        return incumbent, 0, 0

    @lru_cache(maxsize=8000)
    def coverage(word):
        word = word.replace(".", "")
        visited = set()
        at = start
        hit = 0
        for i,e in enumerate(word):
            prev, good = at, edges[at][e]
            at = good
            if (prev,e) in visited:
                continue
            visited.add((prev,e))
            for bad in states:
                if bad == good:
                    continue
                dirty, clean = bad, good
                fault = (prev,e,bad)
                found = obs[clean] != obs[dirty]
                if not found:
                    for later in word[i+1:]:
                        clean = edges[clean][later]
                        dirty = advance(edges,dirty,later,fault)
                        if obs[clean] != obs[dirty]:
                            found = True
                            break
                if found:
                    hit |= ids.setdefault(fault, 1 << len(ids))
        return hit

    ids = {}
    def fold(words):
        seen = 0
        for word in words:
            seen |= coverage(word)
        return seen

    required = fold(incumbent)
    candidates = dict.fromkeys(suffix_deck.plan_task(padded, seed))
    paths = planner._shortest(model, events, width - 1)
    for at, prefix in paths.items():
        for e in events:
            good = edges[at][e]
            endings = {""}
            exact_bit = any(required & ids.get((at,e,s), 0) for s in states)
            for bad in states:
                if bad != good and obs[bad] == obs[good] and not required & ids.get((at,e,bad),0):
                    word = shortest_tail(model,good,bad,(at,e,bad),events,
                                         min(4,width-len(prefix)-1))
                    if word is not None:
                        endings.add(word)
                    if len(endings) >= 3:
                        break
            if exact_bit and len(endings) == 1:
                continue
            for tail in sorted(endings, key=lambda w:(len(w),w)):
                word = prefix + e + tail
                candidates[word.ljust(width, ".")] = None

    # Order by new exact hits and retain a bounded repair pool. Full R1
    # witnesses stay selectable; pair repair can exchange routes with
    # complementary exact protections, rather than dropping any hard bit.
    ranked = sorted(candidates,key=lambda w:(coverage(w) & ~required).bit_count(),reverse=True)
    pool = dict.fromkeys([*ranked[:220], *incumbent])
    deck = repair(incumbent, {w: coverage(w) for w in pool}, required, seed)
    final = fold(deck)
    assert required & ~final == 0
    return deck, required, final


def repair(incumbent, masks, required, seed):
    rng = Random(seed)
    words = list(masks)
    cover = [masks[w] for w in words]
    ids = {w:i for i,w in enumerate(words)}
    basis = [ids[w] for w in incumbent]

    def fold(indices):
        result = 0
        for i in indices:
            result |= cover[i]
        return result

    # Compress exact requirements by their route incidence. One representative
    # per equivalence class suffices for feasibility; full exact masks are
    # retained for final validation and extra-coverage scoring.
    incidence = {}
    left = required
    while left:
        bit = left & -left
        left ^= bit
        choices = tuple(i for i,c in enumerate(cover) if c & bit)
        if not choices:
            return list(incumbent)
        incidence.setdefault(choices, bit)
    classes = tuple(sorted(incidence.items(), key=lambda x: len(x[0])))
    mandatory = {choices[0] for choices, _ in classes if len(choices) == 1}
    winner, high = list(basis), fold(basis).bit_count()
    for attempt in range(36):
        base = list(winner)
        free = [i for i,v in enumerate(base) if v not in mandatory or base.count(v)>1]
        rng.shuffle(free)
        removed = set(free[:3 + attempt % 4])
        if not removed:
            continue
        fixed = [v for i,v in enumerate(base) if i not in removed]
        initial = fold(fixed)
        blocked = set(fixed)
        nodes, seen = 0, set()

        def visit(chosen, held):
            nonlocal winner, high, nodes
            nodes += 1
            if nodes > 100:
                return
            slots = len(removed) - len(chosen)
            gap = required & ~held
            if not gap:
                extras, known, used = list(chosen), held, blocked | set(chosen)
                for _ in range(slots):
                    options = [i for i in range(len(words)) if i not in used]
                    if not options:
                        options = list(range(len(words)))
                    pick = max(options, key=lambda i: (cover[i] & ~known).bit_count())
                    known |= cover[pick]
                    extras.append(pick)
                    used.add(pick)
                score = known.bit_count()
                if score > high:
                    winner, high = fixed + extras, score
                return
            if not slots:
                return
            key = slots, held
            if key in seen:
                return
            seen.add(key)
            choices = next(options for options, bit in classes if gap & bit)
            options = sorted(choices,key=lambda i: ((cover[i] & gap).bit_count(),
                                                     (cover[i] & ~held).bit_count()),
                             reverse=True)[:10]
            for i in options:
                visit((*chosen,i), held | cover[i])
                if nodes > 100:
                    break
        visit((), initial)
    return [words[i] for i in winner]


def plan_task(task,seed):
    deck,_required,_final = _pack(task,seed)
    return deck if "." in task["alphabet"] else [w.replace(".", "") for w in deck]

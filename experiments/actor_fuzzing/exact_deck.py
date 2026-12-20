"""Exact wrong-destination coverage for synthetic finite state tables."""
from collections import deque
from functools import lru_cache
from itertools import combinations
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
    deck = list(incumbent)
    for _ in range(4):
        best, high = None, fold(deck).bit_count()
        for i in range(len(deck)):
            others = fold(deck[:i]+deck[i+1:])
            needed = required & ~others
            for word in pool:
                if word in deck or needed & ~coverage(word):
                    continue
                score = (others | coverage(word)).bit_count()
                if score > high:
                    best, high = ((i,), (word,)), score
        if best is None:
            # Try two-route repairs only after single replacements stall.
            pair_pool = [w for w in ranked[:25] if w not in deck]
            for slots in combinations(range(len(deck)), 2):
                other = fold(w for i,w in enumerate(deck) if i not in slots)
                needed = required & ~other
                for pair in combinations(pair_pool,2):
                    pair_mask = coverage(pair[0]) | coverage(pair[1])
                    if needed & ~pair_mask:
                        continue
                    score = (other | pair_mask).bit_count()
                    if score > high:
                        best, high = (slots, pair), score
        if best is None:
            break
        for slot, word in zip(*best):
            deck[slot] = word
    final = fold(deck)
    assert required & ~final == 0
    return deck, required, final


def plan_task(task,seed):
    deck,_required,_final = _pack(task,seed)
    return deck if "." in task["alphabet"] else [w.replace(".", "") for w in deck]

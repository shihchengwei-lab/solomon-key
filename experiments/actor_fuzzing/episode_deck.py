"""Compress public trigger→follow-up episodes, not entire traces."""
from collections import defaultdict
from functools import lru_cache
from random import Random
from goetia import bathin

from . import planner


def plan_task(task, seed):
    padded = planner._padding(task)
    model = padded["model"]
    edges, observed, start = model["edges"], model["observe"], model["start"]
    local, resources = padded.get("resource_observations") or {}, padded.get("resources") or {}
    original = planner.plan_task(padded, seed)
    events = list(dict.fromkeys(e for e in padded["alphabet"] if e != "."))
    Random(seed).shuffle(events)
    width = bathin.WIDTH
    aliases = {s: tuple(t for t in edges if t != s and observed[t] == observed[s]) for s in edges}
    ep_ids, edge_ids = {}, {}

    def eid(ids,key):
        return ids.setdefault(key,1<<len(ids))

    @lru_cache(maxsize=15000)
    def shortest_read(state, tail):
        other = set(aliases[state])
        for i,e in enumerate(tail):
            state = edges[state][e]
            projected = {edges[s][e] for s in other}
            if any(observed[s] != observed[state] for s in projected):
                return i+1
            other = projected-{state}
            if not other:
                break
        return None

    @lru_cache(maxsize=10000)
    def describe(word):
        word=word.replace(".","")
        state, emask, routes = start,0,0
        entries, positions = [],[start]
        for i,e in enumerate(word):
            nxt=edges[state][e]
            routes |= eid(edge_ids,(state,e))
            tail=word[i+1:i+5]
            lens=set()
            length=shortest_read(nxt,tail)
            if length is not None:
                lens.add(length)
            target=resources.get(e)
            if target is not None:
                for j,f in enumerate(tail):
                    peer=resources.get(f)
                    if peer is not None and peer!=target and peer in local and local[peer][state]!=local[peer][start]:
                        lens.add(j+1)
                        break
            if local and any(local[p][state]==local[p][nxt] for p in local) and observed[state]!=observed[nxt]:
                lens.add(0)
            for stop in sorted(lens)[:3]:
                episode=word[i:i+stop+1]
                # Exact reference trigger/context and ordered witness, not
                # the whole setup or any particular hypothetical destination.
                emask |= eid(ep_ids,(state,episode))
                entries.append((i,state,episode))
            state=nxt
            positions.append(state)
        return emask,routes,entries,positions

    def fold(deck):
        a=b=0
        for word in deck:
            x,y,_,_=describe(word)
            a|=x
            b|=y
        return a,b

    minimum, old_edges=fold(original)
    paths=planner._shortest(model,events,width-1)
    pool={}
    def add(word):
        if 0<len(word)<=width:
            pool.setdefault(word.ljust(width,"."))
    for w in original:
        clean=w.replace(".","")
        _,_,episodes,positions=describe(w)
        for i,s in enumerate(positions):
            if s in paths and len(paths[s])<i:
                add(paths[s]+clean[i:])
            for j in range(i+1,len(positions)):
                if positions[j]==s:
                    add(clean[:i]+clean[j:])
        for i,s,episode in episodes:
            add(paths[s]+episode)
            add(paths[s]+clean[i:])

    @lru_cache(maxsize=None)
    def graft(s):
        result=[]
        for a in events:
            t=edges[s][a]
            for b in events:
                if not old_edges & edge_ids.get((s,a),0) or not old_edges & edge_ids.get((t,b),0):
                    result.append(a+b)
                    if len(result)>=12:
                        return result
        return result

    for w in tuple(pool):
        word=w.rstrip(".")
        end=describe(w)[3][-1]
        for tail in graft(end):
            add(word+tail)

    deck=list(original)
    for _ in range(4):
        covering, old=fold(deck)
        best, high=None,(covering.bit_count(),old.bit_count(),-sum(len(w.rstrip(".")) for w in deck))
        for i,w in enumerate(deck):
            other,visited=fold(deck[:i]+deck[i+1:])
            required=minimum & ~other
            for proposal in pool:
                if proposal in deck:
                    continue
                hit,edge,_,_=describe(proposal)
                if required & ~hit:
                    continue
                value=((hit|other).bit_count(),(edge|visited).bit_count(),
                       -sum(len(x.rstrip(".")) for x in deck)+len(w.rstrip("."))-len(proposal.rstrip(".")))
                if value>high:
                    best,high=(i,proposal),value
        if best is None:
            break
        i,word=best
        deck[i]=word
    assert minimum & ~fold(deck)[0]==0
    return deck if "." in task["alphabet"] else [w.replace(".","") for w in deck]

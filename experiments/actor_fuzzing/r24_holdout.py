"""R24 independent sequential holdout: museum label brackets and toy carousel carts."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table
SEEDS=(39727,39829,39901)

def labels(s,e):
    i=int(e.islower())
    p,k=s[i],s[2]
    e=e.upper()
    if e=="M" and p==0:
        n=1
    elif e=="A" and p in (1,2):
        n=3-p
    elif e=="D" and p==2:
        n,k=3,i+1
    elif e=="R":
        n=1 if p==3 else 0
    else:
        n=p
    return (s[0],n,k) if i else (n,s[1],k)

def carts(s,e):
    i=int(e.islower())
    p,k=s[i],s[2]
    e=e.upper()
    if e=="L":
        n=1 if p in (0,3) else p
    elif e=="F" and p==1:
        n=2
    elif e=="T" and p==2 and s[1-i]!=1:
        n,k=3,(k+1)%3
    elif e=="P":
        n=0
    else:
        n=p
    return (s[0],n,k) if i else (n,s[1],k)

def view(s):
    return tuple(1 if p==2 else p for p in s[:2])+(s[2],)

def actors(e):
    return dict(zip(e,"ABCABCCA"))

DEFS=[
 ("museum-label-brackets","MADRmadr",(0,0,0),labels,view,("lily-label","pine-label"),
  dict(zip("MADR",("mount","align","display","remove"))),actors("MADRmadr"),[
   ("aligning-lily-aligns-pine",(1,1,2),"A",(2,2,2)),
   ("removing-pine-unaligns-lily",(2,3,2),"r",(1,1,2)),
   ("displaying-pine-unaligns-lily",(2,2,1),"d",(1,3,2)),
   ("displaying-lily-keeps-pine-indicator",(2,3,2),"D",(3,3,2)),
   ("removing-pine-clears-indicator",(2,3,2),"r",(2,1,0)),
   ("displaying-unaligned-pine-borrows-lily-alignment",(2,1,1),"d",(2,3,2)),
 ]),
 ("toy-carousel-carts","LFTPlftp",(0,0,0),carts,view,("duck-cart","swan-cart"),
  dict(zip("LFTP",("load","fasten","turn","park"))),actors("LFTPlftp"),[
   ("fastening-swan-fastens-duck",(1,1,1),"f",(2,2,1)),
   ("parking-swan-unfastens-duck",(2,3,1),"p",(1,0,1)),
   ("blocked-swan-turn-fastens-duck",(1,2,1),"t",(2,2,1)),
   ("blocked-duck-turn-ticks-counter",(2,1,1),"T",(2,1,2)),
   ("turning-swan-leaves-old-counter",(3,2,1),"t",(3,3,1)),
   ("parking-duck-also-parks-swan",(3,3,2),"P",(0,0,2)),
 ]),
]

def fixtures():
    tasks, cases = {}, {}
    for key, events, start, step, view, resources, labels, actors, faults in DEFS:
        projections = dict.fromkeys(resources)
        ref = table(events, start, step, view)
        for idx, resource in enumerate(resources):
            projections[resource] = {
                s: json.dumps(json.loads(value)[idx], separators=(",", ":"))
                for s, value in ref["observe"].items()
            }
        tasks[key] = {
            "alphabet": events, "model": ref, "actors": actors,
            "actions": {e: labels[e.upper()] for e in events},
            "resources": {e: resources[0 if e.isupper() else 1] for e in events},
            "resource_observations": projections,
        }
        cases[key] = [{"id": "renamed-correct", "family": None, "model": rename(ref)}]
        for family, target, event, wrong in faults:
            def changed(s, e, target=target, event=event, wrong=wrong, step=step):
                return wrong if (s, e) == (target, event) else step(s, e)
            cases[key].append({"id": family, "family": family, "model": table(events, start, changed, view)})
    return tasks, cases


def score(task, traces, banks=None):
    return score_bank(task, traces, fixtures() if banks is None else banks)


def validate():
    banks = fixtures()
    for key, events, start, step, view, resources, _, _, faults in DEFS:
        print(key, len(banks[0][key]["model"]["edges"]), "reachable states")
        shared_only = []
        for family, target, event, wrong in faults:
            queue = deque([(start, start, "")])
            seen = {(start, start)}
            while queue:
                good, bad, trace = queue.popleft()
                if view(good) != view(bad):
                    break
                for e in events:
                    good_next = step(good, e)
                    bad_next = wrong if (bad, e) == (target, event) else step(bad, e)
                    pair = good_next, bad_next
                    if pair not in seen:
                        seen.add(pair)
                        queue.append((*pair, trace + e))
            else:
                raise AssertionError((key, family, "no distinguishing trace"))
            assert len(trace) <= 12, (key, family, trace)
            outcome = score(key, [trace] * 14, banks)
            assert family in outcome["families"] and not outcome["false_controls"], (key, family)
            expected = step(target, event)
            if expected[:2] == wrong[:2]:
                shared_only.append((family, trace))
            print(f"  {family}: {trace}; {'delayed' if view(expected) == view(wrong) else 'direct'}")
        assert shared_only, key


if __name__ == "__main__":
    validate()

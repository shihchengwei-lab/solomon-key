"""R20 independent toy holdout: wind-up displays and pattern card sleeves."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table
SEEDS=(34303,34449,34589)

def displays(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    e=e.upper()
    if e=="M" and p==0:
        n=1
    elif e=="W" and p in (1,2):
        n=3-p
    elif e=="S" and p==2:
        n,m=3,(m+1)%3
    elif e=="P":
        n=1 if p==3 else 0
    else:
        n=p
    return (s[0],n,m) if i else (n,s[1],m)

def sleeves(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    e=e.upper()
    if e=="O" and p==0:
        n=1
    elif e=="I" and p==1:
        n=2
    elif e=="V" and p!=0 and s[1-i]!=2:
        n,m=p,p
    elif e=="X":
        n=0
    else:
        n=p
    return (s[0],n,m) if i else (n,s[1],m)

def view(s):
    return tuple(1 if p==2 else p for p in s[:2])+(s[2],)

def actors(e):
    return dict(zip(e,"ABCBBCAC"))

DEFS=[
 ("wind-up-shop-displays","MWSPmwsp",(0,0,0),displays,view,("swan","otter"),
  dict(zip("MWSP",("mount","wind","spin","park"))),actors("MWSPmwsp"),[
   ("winding-swan-winds-otter",(1,1,1),"W",(2,2,1)),
   ("parking-otter-unwinds-swan",(2,3,1),"p",(1,1,1)),
   ("spinning-otter-unwinds-swan",(2,2,1),"s",(1,3,2)),
   ("spinning-otter-omits-counter-update",(3,2,1),"s",(3,3,1)),
   ("parking-swan-changes-counter",(3,2,1),"P",(1,2,0)),
   ("parking-otter-removes-swan",(3,3,2),"p",(0,1,2)),
 ]),
 ("paired-pattern-sleeves","OIVXoivx",(0,0,0),sleeves,view,("star","wave"),
  dict(zip("OIVX",("open","insert","view","empty"))),actors("OIVXoivx"),[
   ("inserting-star-also-fills-wave",(1,1,2),"I",(2,2,2)),
   ("emptying-wave-clears-star-insert",(2,2,2),"x",(1,0,2)),
   ("blocked-view-star-removes-wave-insert",(2,2,1),"V",(2,1,1)),
   ("blocked-view-wave-changes-shared-card",(2,2,1),"v",(2,2,2)),
   ("view-wave-keeps-old-shared-card",(1,2,1),"v",(1,2,1)),
   ("emptying-star-clears-shared-visible-card",(2,1,2),"X",(0,1,0)),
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

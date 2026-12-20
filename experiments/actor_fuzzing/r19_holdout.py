"""R19 independent sequential toy panel: pressed leaves and model shop display."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table
SEEDS=(32887,32999,33191)

def leaves(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    e=e.upper()
    if e=="L":
        n=1 if p in (0,3) else p
    elif e=="V" and p in (1,2):
        n=3-p
    elif e=="P" and p==2:
        n,m=3,(m+1)%3
    elif e=="C":
        n=0
    else:
        n=p
    return (s[0],n,m) if i else (n,s[1],m)

def models(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    e=e.upper()
    if e=="O" and p==0:
        n=1
    elif e=="F" and p==1:
        n=2
    elif e=="S" and p==2 and s[1-i]!=1:
        n,m=3,i+1
    elif e=="T":
        n=1 if p in (2,3) else 0
    else:
        n=p
    return (s[0],n,m) if i else (n,s[1],m)

def view(s):
    return tuple(1 if p==2 else p for p in s[:2])+(s[2],)

def actors(e):
    return dict(zip(e,"ABCACBBA"))

DEFS=[
 ("toy-leaf-presses","LVPClvpc",(0,0,0),leaves,view,("elm","ash"),
  dict(zip("LVPC",("load","vent","press","clear"))),actors("LVPClvpc"),[
   ("venting-elm-also-vents-ash",(1,1,1),"V",(2,2,1)),
   ("clearing-ash-compacts-unpressed-elm",(1,3,1),"c",(2,0,1)),
   ("pressing-elm-changes-ash-vent",(2,2,1),"P",(3,1,2)),
   ("pressing-ash-omits-counter-increment",(3,2,1),"p",(3,3,1)),
   ("clearing-elm-advances-counter",(3,1,1),"C",(0,1,2)),
   ("loading-ash-collapses-pressed-elm",(3,3,2),"l",(0,1,2)),
 ]),
 ("model-shop-display","OFSTofst",(0,0,0),models,view,("garden","station"),
  dict(zip("OFST",("open","finish","show","take-down"))),actors("OFSTofst"),[
   ("finishing-station-finishes-garden",(1,1,1),"f",(2,2,1)),
   ("taking-down-garden-unfinishes-station",(3,2,1),"T",(1,1,1)),
   ("blocked-station-show-finishes-garden",(1,2,2),"s",(2,2,2)),
   ("blocked-garden-show-moves-marker",(2,1,2),"S",(2,1,1)),
   ("station-show-keeps-garden-marker",(3,2,1),"s",(3,3,1)),
   ("taking-down-station-also-removes-garden",(3,3,2),"t",(0,1,2)),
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

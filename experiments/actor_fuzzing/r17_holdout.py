"""R17 neutral sequential holdout: fern planters and toy train tickets."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table
SEEDS=(30071,30119,30203)

def fern(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    e=e.upper()
    if e=="P":
        n=1 if p in (0,3) else p
    elif e=="W" and p==1:
        n=2
    elif e=="U" and p==2:
        n,m=3,i+1
    elif e=="D":
        n=0 if p in (0,3) else 1
    else:
        n=p
    return (s[0],n,m) if i else (n,s[1],m)

def tickets(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    e=e.upper()
    if e=="N":
        n=1
    elif e=="V" and p in (1,2):
        n=3-p
    elif e=="S" and p==2 and s[1-i]!=1:
        n,m=3,(m+1)%3
    elif e=="C":
        n=0
    else:
        n=p
    return (s[0],n,m) if i else (n,s[1],m)

def view(s):
    return tuple(1 if p==2 else p for p in s[:2])+(s[2],)

def actors(e):
    return dict(zip(e,"ABCACBBA"))

DEFS=[
 ("fern-tray-arrangements","PWUDpwud",(0,0,0),fern,view,("ribbon-tray","fan-tray"),
  dict(zip("PWUD",("plant","water","unveil","drain"))),actors("PWUDpwud"),[
   ("watering-ribbon-also-waters-fan",(1,1,2),"W",(2,2,2)),
   ("draining-fan-drains-ribbon-after-unveil",(2,3,2),"d",(1,0,2)),
   ("unveiling-fan-drains-ribbon",(2,2,1),"u",(1,3,2)),
   ("unveiling-ribbon-leaves-fan-label",(2,3,2),"U",(3,3,2)),
   ("planting-fan-erases-ribbon-label",(3,1,1),"p",(3,1,0)),
   ("unveiling-unwatered-ribbon-borrows-fan-readiness",(1,2,1),"U",(3,2,1)),
 ]),
 ("toy-train-ticket-sheets","NVSCnvsc",(0,0,0),tickets,view,("park-sheet","pier-sheet"),
  dict(zip("NVSC",("new","validate","stamp","clear"))),actors("NVSCnvsc"),[
   ("validating-pier-validates-park",(1,1,1),"v",(2,2,1)),
   ("clearing-pier-invalidates-park",(2,3,1),"c",(1,0,1)),
   ("blocked-pier-stamp-validates-park",(1,2,2),"s",(2,2,2)),
   ("blocked-park-stamp-increments-counter",(2,1,1),"S",(2,1,2)),
   ("stamping-pier-leaves-old-counter",(3,2,1),"s",(3,3,1)),
   ("clearing-park-also-clears-pier",(3,3,2),"C",(0,0,2)),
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

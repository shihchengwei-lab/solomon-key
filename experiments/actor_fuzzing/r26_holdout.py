"""R26 independent sequential toy holdout: tabletop weather vanes and chalk signs."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table
SEEDS=(42101,42209,42331)

def vanes(s,e):
    i=int(e.islower())
    p,k=s[i],s[2]
    e=e.upper()
    if e=="M" and p in (0,3):
        n=1
    elif e=="B" and p in (1,2):
        n=3-p
    elif e=="S" and p==2:
        n,k=3,i+1
    elif e=="L":
        n=0
    else:
        n=p
    return (s[0],n,k) if i else (n,s[1],k)

def signs(s,e):
    i=int(e.islower())
    p,k=s[i],s[2]
    e=e.upper()
    if e=="D" and p==0:
        n=1
    elif e=="T" and p==1:
        n=2
    elif e=="H" and p==2 and s[1-i]!=2:
        n,k=3,(k+1)%3
    elif e=="E":
        n=1 if p==3 else 0
    else:
        n=p
    return (s[0],n,k) if i else (n,s[1],k)

def view(s):
    return tuple(1 if p==2 else p for p in s[:2])+(s[2],)

def actors(e):
    return dict(zip(e,"ABCABCCA"))

DEFS=[
 ("tabletop-weather-vanes","MBSLmbsl",(0,0,0),vanes,view,("tern","gull"),
  dict(zip("MBSL",("mount","balance","spin","lower"))),actors("MBSLmbsl"),[
   ("balancing-tern-also-balances-gull",(1,1,2),"B",(2,2,2)),
   ("lowering-gull-unbalances-tern",(2,3,2),"l",(1,0,2)),
   ("spinning-gull-unbalances-tern",(2,2,1),"s",(1,3,2)),
   ("spinning-tern-leaves-gull-indicator",(2,3,2),"S",(3,3,2)),
   ("mounting-gull-erases-tern-indicator",(3,3,1),"m",(3,1,0)),
   ("lowering-tern-also-lowers-gull",(3,3,2),"L",(0,0,2)),
 ]),
 ("toy-chalk-signs","DTHEdthe",(0,0,0),signs,view,("blue","amber"),
  dict(zip("DTHE",("draft","trace","hang","erase"))),actors("DTHEdthe"),[
   ("tracing-amber-also-traces-blue",(1,1,1),"t",(2,2,1)),
   ("erasing-amber-untraces-blue",(2,3,1),"e",(1,1,1)),
   ("blocked-amber-hang-untraces-blue",(2,2,1),"h",(1,2,1)),
   ("blocked-blue-hang-ticks-counter",(2,2,2),"H",(2,2,0)),
   ("hanging-amber-leaves-old-counter",(3,2,1),"h",(3,3,1)),
   ("erasing-blue-also-removes-displayed-amber",(3,3,2),"E",(1,0,2)),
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

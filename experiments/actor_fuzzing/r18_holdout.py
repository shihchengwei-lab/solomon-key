"""R18 independent functional holdout: toy marble plaques and felt patches."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table
SEEDS=(31469,31567,31687)

def marble(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    e=e.upper()
    if e=="L":
        n=1 if p==0 else p
    elif e=="F" and p in (1,2):
        n=3-p
    elif e=="R" and p==2:
        n,m=3,i+1
    elif e=="C":
        n=1 if p==3 else 0
    else:
        n=p
    return (s[0],n,m) if i else (n,s[1],m)

def felt(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    e=e.upper()
    if e=="G":
        n=p^1
    elif e=="S":
        n=p|2 if p&1 else p
    elif e=="R":
        n=p&1
    else:
        n=p
        if not s[1-i]&2:
            m=p
    return (s[0],n,m) if i else (n,s[1],m)

def mv(s):
    return tuple(1 if p==2 else p for p in s[:2])+(s[2],)

def fv(s):
    return (bool(s[0]&2),bool(s[1]&2),s[2])

def actors(e):
    return dict(zip(e,"ABCBBCAC"))

DEFS=[
 ("marble-run-plaques","LFRClfrc",(0,0,0),marble,mv,("curl","loop"),
  dict(zip("LFRC",("load","align","run","clear"))),actors("LFRClfrc"),[
   ("aligning-curl-also-aligns-loop",(1,1,2),"F",(2,2,2)),
   ("clearing-loop-misaligns-curl",(2,3,2),"c",(1,1,2)),
   ("running-loop-misaligns-curl",(2,2,1),"r",(1,3,2)),
   ("running-curl-keeps-loop-plaque",(2,3,2),"R",(3,3,2)),
   ("clearing-curl-resets-public-plaque",(2,3,2),"C",(0,3,0)),
   ("unready-loop-runs-using-curl-alignment",(2,1,1),"r",(2,3,2)),
 ]),
 ("felt-patch-postcards","GSRPgsrp",(0,0,0),felt,fv,("mint","dusk"),
  dict(zip("GSRP",("glue","stick","remove","picture"))),actors("GSRPgsrp"),[
   ("gluing-mint-unglues-dusk",(1,1,1),"G",(0,0,1)),
   ("removing-dusk-unglues-mint",(3,3,3),"r",(2,1,3)),
   ("blocked-dusk-picture-glues-mint",(2,1,2),"p",(3,1,2)),
   ("blocked-mint-picture-replaces-shared-card",(1,3,3),"P",(1,3,1)),
   ("dusk-picture-misses-permitted-card-update",(1,3,1),"p",(1,3,1)),
   ("removing-mint-removes-dusk-sticker",(3,3,3),"R",(1,1,3)),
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

"""R16 frozen toy functional holdout: ceramic glaze swabs and semaphore miniatures."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table
SEEDS=(28807,28909,29021)

def swabs(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    e=e.upper()
    if e=="C":
        n=p^1
    elif e=="D":
        n=p|2 if p&1 else p
    elif e=="W":
        n=p&1
    else:
        n,m=p,p
    return (s[0],n,m) if i else (n,s[1],m)

def flags(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    e=e.upper()
    if e=="U" and p==0:
        n=1
    elif e=="R" and p in (1,2):
        n=3-p
    elif e=="S" and p==2 and s[1-i]!=2:
        n,m=3,i+1
    elif e=="D":
        n=0
    else:
        n=p
    return (s[0],n,m) if i else (n,s[1],m)

def sw(s):
    return (bool(s[0]&2),bool(s[1]&2),s[2])

def fl(s):
    return tuple(1 if p==2 else p for p in s[:2])+(s[2],)

def actors(e):
    return dict(zip(e,"ABCBBCAC"))

DEFS=[
 ("ceramic-glaze-swabs","CDWMcdwm",(0,0,0),swabs,sw,("sap-swab","mist-swab"),
  dict(zip("CDWM",("coat","dab","wipe","measure"))),actors("CDWMcdwm"),[
   ("coating-sap-also-uncoats-mist",(1,1,1),"C",(0,0,1)),
   ("wiping-mist-strips-sap-base",(3,3,3),"w",(2,1,3)),
   ("measuring-sap-base-recoats-mist",(1,2,2),"M",(1,3,1)),
   ("wiping-sap-also-wipes-mist",(3,3,3),"W",(1,1,3)),
   ("measuring-mist-reads-sap",(1,3,1),"m",(1,3,1)),
   ("dabbing-sap-incorrectly-changes-meter",(1,3,3),"D",(3,3,0)),
 ]),
 ("semaphore-miniatures","URSDursd",(0,0,0),flags,fl,("east-flag","west-flag"),
  dict(zip("URSD",("unpack","rotate","send","drop"))),actors("URSDursd"),[
   ("rotating-east-also-rotates-west",(1,1,1),"R",(2,2,1)),
   ("dropping-west-reverts-east-angle",(2,3,2),"d",(1,0,2)),
   ("blocked-west-send-reverts-east-angle",(2,2,1),"s",(1,2,1)),
   ("blocked-east-send-changes-last-signal",(2,2,2),"S",(2,2,1)),
   ("west-send-skips-indicator-refresh",(3,2,1),"s",(3,3,1)),
   ("dropping-east-also-drops-west",(3,3,2),"D",(0,0,2)),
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

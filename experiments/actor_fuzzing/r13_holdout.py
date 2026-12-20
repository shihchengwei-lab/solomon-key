"""R13 frozen sequential toy functional panel."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table
SEEDS = (24107, 24223, 24421)

def move(s,e,k,es):
    i=int(e.islower())
    op=es.index(e)%4
    p,q,m=s[i],s[1-i],s[2]
    n=p
    if op==0:
        n=1 if p==0 else p
    elif op==1:
        n=3-p if p in (1,2) else p
    elif op==2 and p==2 and (not k or q!=1):
        n=3
        m=(m+1)%3 if k else i+1
    elif op==3:
        n=1 if not k and p==3 else 0
    return (q,n,m) if i else (n,q,m)

def loom(s,e):
    return move(s,e,0,"SEWFsewf")

def trolley(s,e):
    return move(s,e,1,"LBPDlbpd")

def view(s):
    return tuple(1 if p==2 else p for p in s[:2])+(s[2],)

DEFS=[
    ("mini-loom-swatches","SEWFsewf",(0,0,0),loom,view,("fern-loom","wave-loom"),
     dict(zip("SEWF",("set","even","weave","fold"))),dict(zip("SEWFsewf","ABCDACDB")),[
       ("evening-fern-also-evens-wave",(1,1,2),"E",(2,2,2)),
       ("folding-wave-crinkles-fern",(2,3,2),"f",(1,1,2)),
       ("weaving-wave-creases-ready-fern",(2,2,1),"w",(1,3,2)),
       ("weaving-fern-leaves-display-at-wave",(2,3,2),"W",(3,3,2)),
       ("folding-fern-erases-last-weave-marker",(3,2,1),"F",(1,2,0)),
       ("weaving-unready-wave-borrows-fern-tension",(2,1,1),"w",(2,3,2)),
    ]),
    ("miniature-trolley-tokens","LBPDlbpd",(0,0,0),trolley,view,("opal-trolley","jade-trolley"),
     dict(zip("LBPD",("load","balance","parade","dock"))),dict(zip("LBPDlbpd","ABCDACDB")),[
       ("balancing-opal-also-balances-jade",(1,1,1),"B",(2,2,1)),
       ("docking-jade-unbalances-opal",(2,3,1),"d",(1,0,1)),
       ("parading-jade-unbalances-opal",(2,2,1),"p",(1,3,2)),
       ("idle-opal-parade-ticks-register",(2,1,1),"P",(2,1,2)),
       ("parading-jade-leaves-old-register",(3,2,1),"p",(3,3,1)),
       ("docking-opal-also-docks-jade",(3,3,2),"D",(0,0,2)),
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

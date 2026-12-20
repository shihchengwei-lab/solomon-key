"""R15 frozen functional holdout: miniature stamp pads and lantern puppets."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table
SEEDS = (27739, 27823, 27919)

def pads(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    op=e.upper()
    if op=="I" and p in (0,3):
        n=1
    elif op=="D" and p==1:
        n=2
    elif op=="P" and p==2:
        n,m=3,(m+1)%3
    elif op=="W":
        n=0
    else:
        n=p
    return (s[0],n,m) if i else (n,s[1],m)

def puppets(s,e):
    i=int(e.islower())
    p,m=s[i],s[2]
    op=e.upper()
    if op=="H" and p==0:
        n=1
    elif op=="B" and p in (1,2):
        n=3-p
    elif op=="S" and p==2 and s[1-i]!=2:
        n,m=3,i+1
    elif op=="T":
        n=1 if p==3 else 0
    else:
        n=p
    return (s[0],n,m) if i else (n,s[1],m)

def view(s):
    return tuple(1 if p==2 else p for p in s[:2])+(s[2],)

def actors(es):
    return dict(zip(es,"ABCADCBD"))

DEFS=[
 ("miniature-stamp-pad-desk","IDPWidpw",(0,0,0),pads,view,("plum-pad","ochre-pad"),
  dict(zip("IDPW",("ink","dry","print","wash"))),actors("IDPWidpw"),[
   ("drying-plum-also-dries-ochre",(1,1,1),"D",(2,2,1)),
   ("washing-ochre-rewets-plum",(2,3,1),"w",(1,0,1)),
   ("printing-ochre-rewets-plum",(2,2,1),"p",(1,3,2)),
   ("printing-plum-leaves-count-stale",(2,3,1),"P",(3,3,1)),
   ("washing-plum-erases-ochre-print",(3,3,2),"W",(0,0,2)),
   ("reinking-ochre-ticks-count",(2,3,1),"i",(2,1,2)),
 ]),
 ("lantern-puppet-stands","HBSThbst",(0,0,0),puppets,view,("hare","heron"),
  dict(zip("HBST",("hang","balance","show","take-down"))),actors("HBSThbst"),[
   ("balancing-hare-balances-heron",(1,1,1),"B",(2,2,1)),
   ("taking-down-heron-unbalances-hare",(2,3,2),"t",(1,1,2)),
   ("blocked-show-heron-unbalances-hare",(2,2,1),"s",(1,2,1)),
   ("blocked-show-hare-moves-indicator",(2,2,2),"S",(2,2,1)),
   ("showing-heron-leaves-hare-indicator",(3,2,1),"s",(3,3,1)),
   ("taking-down-hare-erases-indicator",(3,3,2),"T",(1,3,0)),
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

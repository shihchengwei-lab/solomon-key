"""R22 public toy contracts authoring stage, before private variants."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table
SEEDS=(37201,37307,37423)

def beads(s,e):
    i=int(e.islower())
    p,k=s[i],s[2]
    e=e.upper()
    if e=="S":
        n=p^1
    elif e=="T":
        n=p|2 if p&1 else p
    elif e=="C":
        n=p&1
    else:
        n,k=p,p
    return (s[0],n,k) if i else (n,s[1],k)

def reels(s,e):
    i=int(e.islower())
    p,k=s[i],s[2]
    e=e.upper()
    if e=="T" and p==0:
        n=1
    elif e=="W" and p in (1,2):
        n=3-p
    elif e=="P" and p==2 and s[1-i]!=2:
        n,k=3,i+1
    elif e=="U":
        n=1 if p==3 else 0
    else:
        n=p
    return (s[0],n,k) if i else (n,s[1],k)

def bv(s):
    return (bool(s[0]&2),bool(s[1]&2),s[2])

def rv(s):
    return tuple(1 if p==2 else p for p in s[:2])+(s[2],)

def actors(e):
    return dict(zip(e,"ABCACBBA"))

# A bead card's mirror records the chosen strand only. String/tie/clip do
# not change the mirror. One strand never borrows the other's readiness.
# Playing a reel needs it ready and a free player: if both are wound, play
# waits. The pointer tracks the last successful play; return preserves it.
PUBLIC_DEFS=[
 ("bead-strand-mirrors","STCMstcm",(0,0,0),beads,bv,("round","square"),
  dict(zip("STCM",("string","tie","clip","mirror"))),actors("STCMstcm")),
 ("miniature-paper-reels","TWPUtwpu",(0,0,0),reels,rv,("brook","grove"),
  dict(zip("TWPU",("thread","wind","play","unthread"))),actors("TWPUtwpu")),
]

def obligations(task):
    m=task["model"]
    out=[]
    for resource in sorted(task["resource_observations"]):
        chars=[e for e in task["alphabet"] if task["resources"][e]==resource]
        presenting=[e for e in chars if task["actions"][e] in ("mirror","play")]
        adjusting=[e for e in chars if task["actions"][e] in ("wind","thread","string","tie")]
        peer_presentation=[e for e in task["alphabet"] if e not in chars and task["actions"][e] in ("mirror","play")]
        for e in presenting:
            changes=[]; stable=[]
            for state,row in m["edges"].items():
                a=json.loads(m["observe"][state]); b=json.loads(m["observe"][row[e]])
                (changes if a[-1]!=b[-1] else stable).append(state)
            out.extend([
                {"id":resource+"-shared-update","events":[e],"before":changes},
                {"id":resource+"-shared-preserve","events":[e],"before":stable},
            ])
        for effect in ("stable","change"):
            out.extend([
                {"id":resource+"-prepare-then-observe-"+effect,"events":adjusting,
                 "follow_events":presenting,"follow_effect":effect},
                {"id":resource+"-operate-then-observe-peer-"+effect,"events":chars,
                 "follow_events":peer_presentation,"follow_effect":effect},
            ])
    return out

FAULTS=[
 [
    ("string-round-unstrings-square",(1,1,1),"S",(0,0,1)),
    ("clip-square-unstrings-round",(3,3,3),"c",(2,1,3)),
    ("mirror-round-adds-string-to-square",(1,2,2),"M",(1,3,1)),
    ("mirror-square-reads-round",(1,3,1),"m",(1,3,1)),
    ("tie-square-replaces-visible-mirror",(3,1,3),"t",(3,3,1)),
    ("clip-round-removes-both-beads",(3,3,3),"C",(1,1,3)),
 ],
 [
    ("winding-brook-winds-grove",(1,1,1),"W",(2,2,1)),
    ("returning-grove-unwinds-brook",(2,3,2),"u",(1,1,2)),
    ("blocked-grove-play-unwinds-brook",(2,2,1),"p",(1,2,1)),
    ("blocked-brook-play-moves-pointer",(2,2,2),"P",(2,2,1)),
    ("grove-play-keeps-brook-pointer",(3,2,1),"p",(3,3,1)),
    ("unthreading-brook-clears-grove-pointer",(3,3,2),"U",(1,3,0)),
 ],
]
DEFS=[(*d,f) for d,f in zip(PUBLIC_DEFS,FAULTS)]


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
        tasks[key]["functional_obligations"] = obligations(tasks[key])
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

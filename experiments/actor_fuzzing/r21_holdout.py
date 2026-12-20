"""R21 public toy functional contracts. Authored before the variant bank."""
import json
from collections import deque
from .lineage_holdout import rename, score as score_bank, table
SEEDS=(35911,36013,36109)

def tops(s,e):
    i=int(e.islower())
    p,k=s[i],s[2]
    e=e.upper()
    if e=="M":
        n=1 if p==0 else p
    elif e=="W" and p in (1,2):
        n=3-p
    elif e=="S" and p==2:
        n,k=3,i+1
    elif e=="B":
        n=0
    else:
        n=p
    return (s[0],n,k) if i else (n,s[1],k)

def scrolls(s,e):
    i=int(e.islower())
    p,k=s[i],s[2]
    e=e.upper()
    if e=="L" and p in (0,3):
        n=1
    elif e=="R" and p==1:
        n=2
    elif e=="E" and p==2 and s[1-i]!=1:
        n,k=3,(k+1)%3
    elif e=="C":
        n=0
    else:
        n=p
    return (s[0],n,k) if i else (n,s[1],k)

def view(s):
    return tuple(1 if p==2 else p for p in s[:2])+(s[2],)

def actors(e):
    return dict(zip(e,"ABCACBBA"))

# Each event acts on its own resource; its peer must be unchanged.
# Mount and wind alter only the selected top. An unready spin is a no-op.
# The shared pointer identifies the top last successfully spun.
# Lay, roll and clear alter only the selected scroll. Expose needs a rolled
# scroll and an unobstructed viewer. Failed exposure must do nothing.
# The shared counter advances only on a successful exposure.
PUBLIC_DEFS=[
 ("toy-spinning-top-stand","MWSBmwsb",(0,0,0),tops,view,("tin-top","wood-top"),
  dict(zip("MWSB",("mount","wind","spin","box"))),actors("MWSBmwsb")),
 ("toy-scroll-viewers","LREClrec",(0,0,0),scrolls,view,("fern-scroll","river-scroll"),
  dict(zip("LREC",("lay","roll","expose","clear"))),actors("LREClrec")),
]

def obligations(task):
    m=task["model"]
    out=[]
    for resource in sorted(task["resource_observations"]):
        chars=[e for e in task["alphabet"] if task["resources"][e]==resource]
        presenting=[e for e in chars if task["actions"][e] in ("spin","expose")]
        adjusting=[e for e in chars if task["actions"][e] in ("wind","roll","mount","lay")]
        peer_presentation=[e for e in task["alphabet"] if e not in chars and task["actions"][e] in ("spin","expose")]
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
    ("winding-tin-winds-wood",(1,1,2),"W",(2,2,2)),
    ("boxing-wood-unwinds-tin",(2,3,2),"b",(1,0,2)),
    ("spinning-wood-unwinds-tin",(2,2,1),"s",(1,3,2)),
    ("spinning-wood-keeps-tin-pointer",(3,2,1),"s",(3,3,1)),
    ("boxing-tin-clears-wood-pointer",(2,3,2),"B",(0,3,0)),
    ("wood-spins-unwound-using-tin-wind",(2,1,1),"s",(2,3,2)),
 ],
 [
    ("rolling-river-rolls-fern",(1,1,1),"r",(2,2,1)),
    ("clearing-river-unrolls-fern",(2,3,2),"c",(1,0,2)),
    ("blocked-river-exposure-rolls-fern",(1,2,1),"e",(2,2,1)),
    ("blocked-fern-exposure-advances-shared-tally",(2,1,1),"E",(2,1,2)),
    ("river-exposure-skips-shared-tally",(3,2,1),"e",(3,3,1)),
    ("clearing-fern-also-clears-displayed-river",(3,3,2),"C",(0,0,2)),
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

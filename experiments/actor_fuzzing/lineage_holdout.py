"""Furcas blind functional holdout; standard-library-only fixture builder."""
import json
from collections import deque
from pathlib import Path

SEEDS = (6521, 6653, 6869)

def table(events, start, fn, show):
    ids, names, edges, observations = {start: "s0"}, [start], {}, {}
    for state in names:
        row = {}
        current = ids[state]
        observations[current] = json.dumps(show(state), separators=(",", ":"))
        for e in events:
            nxt = fn(state, e)
            if nxt not in ids:
                ids[nxt] = "s" + str(len(ids))
                names.append(nxt)
            row[e] = ids[nxt]
        edges[current] = row
    return {"start": "s0", "edges": edges, "observe": observations}

def rename(m):
    return {"start": "x"+m["start"],
            "edges": {"x"+s:{e:"x"+n for e,n in row.items()} for s,row in m["edges"].items()},
            "observe": {"x"+s:o for s,o in m["observe"].items()}}

# Fictional baton routines. Phases 0..3 allocate sequential holders
# Ari, Bo, Cai, Ari. Phase 4 can occur only in a deliberately faulty table.
def batons(s,e):
    blue,red,lamp=s
    i=0 if e.isupper() else 1
    phase=s[i]
    evt=e.upper()
    if evt in "ABC" and phase<3 and evt=="BCA"[phase]:
        return (phase+1,red,lamp) if i==0 else (blue,phase+1,lamp)
    if evt in "XYZ":
        return blue,red,"ABCAB"[phase]=="ABC"["XYZ".index(evt)]
    return s

def baton_view(s):
    return bool(s[0]),bool(s[1]),s[2]

# Fictional pocket press; colors 1..3 remain hidden until pressing.
# Lamp shows whether the last printed ink was cool (2).
def ink(s,e):
    star,moon,lamp=s
    i=0 if e.isupper() else 1
    evt=e.upper()
    if evt in "ABC":
        tone=1+"ABC".index(evt)
        return (tone,moon,lamp) if i==0 else (star,tone,lamp)
    if evt=="P" and s[i]:
        return (0,moon,s[i]==2) if i==0 else (star,0,s[i]==2)
    if evt=="X" and s[i]:
        return (0,moon,lamp) if i==0 else (star,0,lamp)
    return s

BATON_EVENTS="ABCXYZabcxyz"
INK_EVENTS="ABCPXabcpx"
META={
    "rehearsal-batons":{
        "actors":{e:{"A":"Ari","B":"Bo","C":"Cai","X":"Ari","Y":"Bo","Z":"Cai"}[e.upper()] for e in BATON_EVENTS},
        "actions":{e:"handoff" if e.upper() in "ABC" else "cue-check" for e in BATON_EVENTS},
        "resources":{e:"blue-baton" if e.isupper() else "red-baton" for e in BATON_EVENTS},
    },
    "pocket-print-studio":{
        "actors":{**dict.fromkeys("Aa","Aya"),**dict.fromkeys("BbXx","Bao"),**dict.fromkeys("CcPp","Cy")},
        "actions":{e:{"A":"mix","B":"mix","C":"mix","P":"print","X":"clear"}[e.upper()] for e in INK_EVENTS},
        "resources":{e:"star-tile" if e.isupper() else "moon-tile" for e in INK_EVENTS},
    },
}
DEFS=[
    ("rehearsal-batons", BATON_EVENTS, (0,0,False), batons, baton_view, [
        ("third-blue-handoff-stale-recipient", (2,0,False), "A", (4,0,False)),
        ("red-handoff-also-advances-blue", (1,1,False), "c", (2,2,False)),
        ("wrong-associated-prop-read", (1,2,False), "y", (1,2,True)),
        ("early-receipt-skips-required-handoff", (0,1,True), "C", (2,1,True)),
        ("second-blue-handoff-resets-red", (1,2,True), "C", (2,0,True)),
    ]),
    ("pocket-print-studio", INK_EVENTS, (0,0,False), ink, baton_view, [
        ("subsequent-mix-does-not-replace-tone", (1,3,False), "B", (1,3,False)),
        ("printing-tile-reads-other-tone", (2,1,False), "P", (0,1,False)),
        ("clearing-one-tile-discards-the-other", (2,2,True), "x", (0,0,True)),
        ("printing-does-not-clear-tile", (1,2,False), "p", (1,2,True)),
        ("mixing-dims-lamp", (0,2,True), "A", (1,2,False)),
    ]),
]

def fixtures():
    tasks,cases = {},{}
    for key,events,start,fn,show,variants in DEFS:
        m = table(events,start,fn,show)
        tasks[key] = {"alphabet":events, "model":m, **META[key]}
        cases[key] = [{"id":"renamed-correct","family":None,"model":rename(m)}]
        for fid,target,event,wrong in variants:
            def changed(s,e,target=target,event=event,wrong=wrong,fn=fn):
                return wrong if (s,e)==(target,event) else fn(s,e)
            cases[key].append({"id":fid,"family":fid,"model":table(events,start,changed,show)})
    return tasks,cases

def run(m, trace):
    state = m["start"]
    out = [m["observe"][state]]
    for e in trace:
        state = m["edges"][state][e]
        out.append(m["observe"][state])
    return out

def score(task, traces, banks=None):
    """Score family hits for one task/seed. Strict budget, no function execution."""
    tasks,cases = banks if banks is not None else fixtures()
    spec = tasks[task]
    if len(traces) != 14 or any(not 0 < len(t) <= 12 or set(t)-set(spec["alphabet"]) for t in traces):
        raise ValueError("expected 14 nonempty traces of up to 12 public events each")
    expected = [run(spec["model"],trace) for trace in traces]
    hits = [v for v in cases[task] if any(run(v["model"],t)!=o for t,o in zip(traces,expected))]
    return {"families": sorted({v["family"] for v in hits if v["family"]}),
            "false_controls": [v["id"] for v in hits if not v["family"]]}

def validate():
    banks=fixtures()
    for key,events,start,fn,show,variants in DEFS:
        for family,target,event,wrong in variants:
            initial=(start,start)
            queue=deque([(initial,"")])
            seen={initial}
            while queue:
                (good,bad),w=queue.popleft()
                if show(good)!=show(bad):
                    break
                for e in events:
                    good_next=fn(good,e)
                    bad_next=wrong if (bad,e)==(target,event) else fn(bad,e)
                    pair=(good_next,bad_next)
                    if pair not in seen:
                        seen.add(pair)
                        queue.append((pair,w+e))
            else:
                raise AssertionError((key,family,"no distinguishing trace"))
            assert len(w)<=12,(key,family,w)
            outcomes=score(key,[w]*14,banks)
            assert family in outcomes["families"] and not outcomes["false_controls"], (key,family)
            print(key,family,len(w),"masked-first-step" if show(fn(target,event))==show(wrong) else "direct")

if __name__ == "__main__":
    validate()
    here=Path(__file__).parent
    tasks,cases=fixtures()
    for name,payload in [("board.json",{"seeds":SEEDS,"tasks":tasks}),("cases.json",cases)]:
        (here/name).write_text(json.dumps(payload,sort_keys=True,separators=(",",":"))+"\n")



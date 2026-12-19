"""Furcas blind functional holdout; standard-library-only fixture builder."""
import json
from collections import deque
from pathlib import Path

SEEDS = (1291, 1481, 1693)

def table(events, start, fn):
    ids, names, edges, observations = {start: "s0"}, [start], {}, {}
    for state in names:
        row = {}
        current = ids[state]
        observations[current] = json.dumps(state, separators=(",", ":"))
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

# Stationary bike video game: gear [1,3], displayed speed [0,3], pause flag.
def arcade_bike(s,e):
    gear,speed,pause=s
    if e=="P": return gear,speed,not pause
    if pause: return s
    if e=="U" and speed and gear<3: return gear+1,speed,pause
    if e=="D" and gear>1: return gear-1,speed,pause
    if e=="A": return gear,min(3,speed+(2 if gear==3 else 1)),pause
    if e=="C": return gear,max(0,speed-1),pause
    return s

# Craft paint cup: red and blue units [0,2], stirred flag. Colored stock
# additions undo the mix; sampling mixed two-color stock draws one from each.
def paint_cup(s,e):
    r,b,m=s
    if e=="R" and r<2: return r+1,b,False
    if e=="B" and b<2: return r,b+1,False
    if e=="S" and r+b: return r,b,True
    if e=="T" and m and r and b: return r-1,b-1,True
    if e=="E" and r+b: return 0,0,False
    return s

DEFS = [
    ("arcade-bike", "PUDAC", (1,0,False), arcade_bike, [
        ("paused-pedaling", (2,1,True), "A", (2,2,True)),
        ("resume-speed-retention", (3,3,True), "P", (3,0,False)),
        ("coast-gear-retention", (3,1,False), "C", (2,0,False)),
        ("upper-gear-clamp", (3,2,False), "U", (1,2,False)),
        ("top-gear-acceleration", (3,0,False), "A", (3,1,False)),
    ]),
    ("paint-cup", "RBSTE", (0,0,False), paint_cup, [
        ("overfill-keeps-mix", (2,1,True), "R", (2,1,False)),
        ("pigment-withdrawal-balance", (2,1,True), "T", (1,1,True)),
        ("unmixed-sample-noop", (1,2,False), "T", (0,1,False)),
        ("sampling-single-pigment-noop", (2,0,True), "T", (1,0,True)),
        ("add-after-sampling-breaks-mix", (0,0,True), "B", (0,1,True)),
    ]),
]

def fixtures():
    tasks,cases = {},{}
    for key,events,start,fn,variants in DEFS:
        m = table(events,start,fn)
        tasks[key] = {"alphabet":events, "model":m}
        cases[key] = [{"id":"renamed-correct","family":None,"model":rename(m)}]
        for fid,target,event,wrong in variants:
            def changed(s,e,target=target,event=event,wrong=wrong,fn=fn):
                return wrong if (s,e)==(target,event) else fn(s,e)
            cases[key].append({"id":fid,"family":fid,"model":table(events,start,changed)})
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
    for key,events,start,fn,variants in DEFS:
        queue = deque([(start,"")])
        seen = {start:""}
        while queue:
            state,w = queue.popleft()
            for e in events:
                n=fn(state,e)
                if n not in seen:
                    seen[n]=w+e
                    queue.append((n,w+e))
        for family,state,event,wrong in variants:
            w = seen[state]+event
            assert len(w) <= 12
            assert fn(state,event) != wrong
            outcomes = score(key, [w]*14)
            assert family in outcomes["families"] and not outcomes["false_controls"], (key,family)
            print(key, family, len(w))

if __name__ == "__main__":
    validate()
    here=Path(__file__).parent
    tasks,cases=fixtures()
    for name,payload in [("board.json",{"seeds":SEEDS,"tasks":tasks}),("cases.json",cases)]:
        (here/name).write_text(json.dumps(payload,sort_keys=True,separators=(",",":"))+"\n")


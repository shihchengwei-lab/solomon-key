"""Furcas blind functional holdout; standard-library-only fixture builder."""
import json
from collections import deque
from pathlib import Path

SEEDS = (389, 457, 509)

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

# moisture [0,3], cumulative successful waterings today [0,3], cover on/off.
def greenhouse(s,e):
    wet,n,cover = s
    if e == "W" and wet < 3 and n < 3: return wet+1,n+1,cover
    if e == "S" and not cover and wet > 0: return wet-1,n,cover
    if e == "C": return wet,n,True
    if e == "U": return wet,n,False
    if e == "D": return wet,0,cover
    return s

# waiting loads [0,2], firing status, ledger of completed jobs [0,3].
def kiln(s,e):
    q,busy,done = s
    if e == "A" and q < 2: return q+1,busy,done
    if e == "B" and q and not busy: return q-1,True,done
    if e == "F" and busy: return q,False,min(3,done+1)
    if e == "X" and busy: return q,False,done
    if e == "R" and not busy: return q,busy,0
    return s

DEFS = [
    ("greenhouse", "WSCUD", (0,0,False), greenhouse, [
        ("quota", (1,3,False), "W", (2,3,False)),
        ("cover-evaporation", (2,2,True), "S", (1,2,True)),
        ("evaporation-ledger", (3,3,False), "S", (2,2,False)),
        ("day-carryover", (2,3,True), "D", (0,0,True)),
        ("watering-cover", (2,1,True), "W", (3,2,False)),
    ]),
    ("ceramic-kiln", "ABFXR", (0,False,0), kiln, [
        ("idle-completion", (1,False,1), "F", (1,False,2)),
        ("cancel-counted", (1,True,1), "X", (1,False,2)),
        ("busy-reset", (2,True,2), "R", (2,True,0)),
        ("queue-during-firing", (1,True,0), "A", (2,False,0)),
        ("full-queue", (2,False,1), "A", (1,False,1)),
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


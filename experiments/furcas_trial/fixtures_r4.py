"""Furcas blind functional holdout; standard-library-only fixture builder."""
import json
from collections import deque
from pathlib import Path

SEEDS = (1879, 2081, 2269)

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

# Teleprompter: line index [0,4], currently scrolling, saved cue [-1,4].
def teleprompt(s,e):
    i,rolling,saved=s
    if e=="G": return i,not rolling,saved
    if e=="T" and rolling and i<4: return i+1,rolling,saved
    if e=="T" and rolling and i==4: return i,False,saved
    if e=="B": return i,rolling,i
    if e=="R" and saved>=0: return saved,False,saved
    return s

# Quiz rounds: correct streak [0,3], displayed tier [0,2], hint armed.
def quiz(s,e):
    streak,tier,hint=s
    if e=="H": return streak,tier,True
    if e=="K" and hint: return streak,tier,False
    if e=="K" and streak<3: return streak+1,tier,False
    if e=="L": return 0,tier,False
    if e=="U" and streak==3 and tier<2: return 0,tier+1,hint
    return s

# Display model railway timetable: scheduled simulated trains [0,3],
# platform flag [0,1], layout marker [0,2]. Platform flag is a toy UI mode.
def timetable(s,e):
    n,p,m=s
    if e=="A" and n<3: return n+1,p,m
    if e=="D" and n: return n-1,p,m
    if e=="P": return n,1-p,m
    if e=="M": return n,p,(m+1)%3
    if e=="E": return 0,p,m
    return s

# Museum audio guide's basket of selected exhibit notes: note count [0,3],
# language toggle, pages printed [0,2]. This is an offline fictional UI.
def museum_notes(s,e):
    notes,lang,printed=s
    if e=="A" and notes<3: return notes+1,lang,printed
    if e=="L": return notes,not lang,printed
    if e=="P" and notes and printed<2: return 0,lang,printed+1
    if e=="D" and notes: return notes-1,lang,printed
    if e=="R": return notes,lang,0
    return s

DEFS=[
    ("teleprompter", "GTBR", (0,False,-1), teleprompt, [
        ("paused-step-keeps-cue", (2,False,1), "T", (3,False,1)),
        ("end-stop-keeps-cue", (4,True,2), "T", (4,False,4)),
        ("return-cue-stops-scroll", (3,True,1), "R", (1,True,1)),
        ("bookmark-keeps-scroll", (2,True,0), "B", (2,False,2)),
        ("pause-keeps-line", (3,True,2), "G", (2,False,2)),
    ]),
    ("classroom-quiz", "HKLU", (0,0,False), quiz, [
        ("hinted-answer-keeps-streak", (2,1,True), "K", (3,1,False)),
        ("wrong-answer-keeps-tier", (2,1,False), "L", (0,0,False)),
        ("upgrade-keeps-hint", (3,0,True), "U", (0,1,False)),
        ("tier-cap-keeps-streak", (3,2,False), "U", (0,2,False)),
        ("upgrading-too-early", (2,1,False), "U", (0,2,False)),
    ]),
    ("model-timetable", "ADPME", (0,0,0), timetable, [
        ("platform-change-keeps-count", (2,0,1), "P", (1,1,1)),
        ("empty-delete-noop", (0,1,2), "D", (0,1,1)),
        ("reset-keeps-layout", (2,1,2), "E", (0,1,0)),
        ("full-add-noop", (3,1,1), "A", (3,0,1)),
        ("layout-wrap-keeps-platform", (1,1,2), "M", (1,0,0)),
    ]),
    ("museum-notes", "ALPDR", (0,False,0), museum_notes, [
        ("capped-print-keeps-notes", (1,True,2), "P", (0,True,2)),
        ("language-keeps-printed", (2,False,1), "L", (2,True,0)),
        ("empty-print-noop", (0,True,1), "P", (0,True,2)),
        ("reset-keeps-selected-notes", (2,True,1), "R", (0,True,0)),
        ("delete-keeps-print-count", (2,False,2), "D", (1,False,1)),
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


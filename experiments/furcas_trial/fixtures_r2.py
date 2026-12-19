"""Furcas blind functional holdout; standard-library-only fixture builder."""
import json
from collections import deque
from pathlib import Path

SEEDS = (947, 1091, 1223)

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

# photos [0,3], selected index (0 means empty), edit preview, saved copies [0,3].
def contact_sheet(s,e):
    photos, pos, edit, saved = s
    if e == "A" and photos < 3: return photos+1, max(1,pos),edit,saved
    if e == "N" and photos > 1: return photos, pos % photos + 1,False,saved
    if e == "E" and photos: return photos,pos,not edit,saved
    if e == "D" and photos: return photos-1,min(pos,photos-1),False,saved
    if e == "S" and photos and edit: return photos,pos,False,min(3,saved+1)
    return s

# portions [1,4], selected unit (0 = grams, 1 = ounces), manual trim [-1,1],
# bookmark (0 = unset, else a remembered portion count). Unit/trim are UI settings.
def recipe_card(s,e):
    portions,unit,trim,bookmark = s
    if e == "+" and portions < 4: return portions+1,unit,0,bookmark
    if e == "-" and portions > 1: return portions-1,unit,0,bookmark
    if e == "U": return portions,1-unit,trim,bookmark
    if e == "T": return portions,unit,(trim+2)%3-1,bookmark
    if e == "B": return portions,unit,trim,portions
    if e == "R" and bookmark and bookmark != portions: return bookmark,unit,0,bookmark
    return s

DEFS = [
    ("photo-contact-sheet", "ANEDS", (0,0,False,0), contact_sheet, [
        ("selection-wrap", (3,3,False,0), "N", (3,2,False,0)),
        ("delete-current-last", (3,3,True,0), "D", (2,1,False,0)),
        ("preview-navigation", (3,2,True,1), "N", (3,3,True,1)),
        ("duplicate-save", (2,1,False,2), "S", (2,1,False,3)),
        ("saved-count-ceiling", (1,1,True,3), "S", (1,1,False,0)),
    ]),
    ("recipe-card", "+-UTBR", (1,0,0,0), recipe_card, [
        ("upper-clamp-preserves-trim", (4,1,1,0), "+", (4,1,0,0)),
        ("unit-change-keeps-bookmark", (2,0,1,1), "U", (2,1,1,0)),
        ("restore-stays-selected-unit", (3,1,0,1), "R", (1,0,0,1)),
        ("equal-restore-noop", (2,1,1,2), "R", (2,1,0,2)),
        ("manual-trim-wrap", (2,0,1,3), "T", (2,0,0,3)),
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


"""Furcas blind functional holdout; standard-library-only fixture builder."""
import json
from collections import deque
from pathlib import Path

SEEDS = (3083, 3299, 3511)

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

# Board-game scorecard: visible points [0,3] and round marker [0,1].
# Bookmark is private until restored; restoring points never changes the round.
def scorecard(s,e):
    points,round_,mark=s
    if e=="A": return min(3,points+1),round_,mark
    if e=="D": return max(0,points-1),round_,mark
    if e=="N": return 0,1-round_,mark
    if e=="B": return points,round_,points
    if e=="R": return mark,round_,mark
    return s

# Sound editor: visible clip length [0,3] and editing mode (crop/keep);
# staged crop flag not visible until commit shortens the sample.
def sound_editor(s,e):
    length,mode,staged=s
    if e=="A": return min(3,length+1),mode,staged
    if e=="B" and length and mode: return length,mode,True
    if e=="M": return length,not mode,staged
    if e=="C" and staged and length: return length-1,mode,False
    if e=="X": return length,mode,False
    return s

# Toy cafeteria: trays served [0,2], visible menu group [0,1],
# most recent unconfirmed group or no choice (-1) hidden from main view.
def cafeteria(s,e):
    served,group,choice=s
    if e=="M": return served,1-group,choice
    if e=="S": return served,group,group
    if e=="C" and choice>=0 and served<2: return served+1,choice,-1
    if e=="R": return 0,group,choice
    if e=="X": return served,group,-1
    return s

def display(state): return state[:2]

DEFS=[
    ("board-scorecard", "ADNBR", (0,0,0), scorecard, display, [
        ("next-round-erases-bookmark", (2,0,2), "N", (0,1,0)),
        ("increment-overwrites-bookmark", (1,1,0), "A", (2,1,2)),
        ("bookmark-does-not-save", (2,1,0), "B", (2,1,0)),
        ("restore-rewinds-round", (0,1,2), "R", (2,0,2)),
        ("point-clamp-wrap", (3,1,2), "A", (0,1,2)),
    ]),
    ("sound-clip-crop", "ABMCX", (1,False,False), sound_editor, display, [
        ("mode-toggle-discards-stage", (2,True,True), "M", (2,False,False)),
        ("append-discards-stage", (2,True,True), "A", (3,True,False)),
        ("cancel-keeps-stage", (2,False,True), "X", (2,False,True)),
        ("crop-commit-switches-mode", (2,True,True), "C", (1,False,False)),
        ("staging-crops-early", (3,True,False), "B", (2,True,True)),
    ]),
    ("cafeteria-selection", "MSCRX", (0,0,-1), cafeteria, display, [
        ("menu-switch-overwrites-choice", (1,0,0), "M", (1,1,1)),
        ("reset-discards-selection", (2,1,0), "R", (0,1,-1)),
        ("cancel-returns-to-last-menu", (1,0,1), "X", (1,1,-1)),
        ("confirmation-uses-visible-menu", (1,1,0), "C", (2,1,-1)),
        ("full-counter-drops-pending", (2,0,1), "C", (2,0,-1)),
    ]),
]

def fixtures():
    tasks,cases = {},{}
    for key,events,start,fn,show,variants in DEFS:
        m = table(events,start,fn,show)
        tasks[key] = {"alphabet":events, "model":m}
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



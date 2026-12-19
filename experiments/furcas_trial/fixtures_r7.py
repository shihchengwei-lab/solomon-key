"""Furcas blind functional holdout; standard-library-only fixture builder."""
import json
from collections import deque
from pathlib import Path

SEEDS = (3739, 4001, 4219)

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

# Handloom training simulator: visible rows [0,3] and face [0,1].
# A stored weave toggle affects which face is selected for the next row.
def handloom(s,e):
    rows,face,reserve=s
    if e=="F": return rows,1-face,reserve
    if e=="S": return rows,face,True
    if e=="C": return rows,face,False
    if e=="W" and rows<3: return rows+1,1-face if reserve else face,False
    if e=="U" and rows: return rows-1,face,reserve
    return s

# Toy planetary diagram: visible planet index [0,2] and render clock [0,1].
# The hidden direction flips on a command, observed on advance.
def orbit_diagram(s,e):
    planet,clock,back=s
    if e=="F": return planet,clock,not back
    if e=="A": return (planet+(-1 if back else 1))%3,clock,back
    if e=="T": return planet,1-clock,back
    if e=="Z": return 0,clock,back
    return s

# Model bridge kit: shown deck panel count [0,3], inspection indicator [0,1].
# A spare strut in the tray enables the next addition and is hidden in view.
def bridge_kit(s,e):
    deck,passed,spare=s
    if e=="L": return deck,passed,True
    if e=="A" and spare and deck<3: return deck+1,0,False
    if e=="I" and deck: return deck,1,spare
    if e=="R" and deck: return deck-1,0,spare
    if e=="D": return deck,passed,False
    return s

def display(state): return state[:2]

DEFS=[
    ("handloom-practice", "FSCWU", (0,0,False), handloom, display, [
        ("face-turn-forgets-reserved-weave", (1,0,True), "F", (1,1,False)),
        ("unweave-clears-reservation", (2,1,True), "U", (1,1,False)),
        ("full-spool-consumes-reservation", (3,1,True), "W", (3,1,False)),
        ("committed-row-does-not-flip", (2,0,True), "W", (3,0,False)),
        ("unweave-flips-face", (2,1,False), "U", (1,0,False)),
    ]),
    ("orrery-display", "FATZ", (0,0,False), orbit_diagram, display, [
        ("clock-flip-resets-direction", (2,0,True), "T", (2,1,False)),
        ("origin-reset-resets-direction", (1,1,True), "Z", (0,1,False)),
        ("direction-flip-ignored", (1,1,False), "F", (1,1,False)),
        ("reverse-wrap-skip", (0,1,True), "A", (1,1,True)),
        ("advance-resets-clock", (2,1,False), "A", (0,0,False)),
    ]),
    ("scale-bridge-kit", "LAIRD", (0,0,False), bridge_kit, display, [
        ("inspection-disposes-of-spare", (1,0,True), "I", (1,1,False)),
        ("removal-consumes-spare", (2,1,True), "R", (1,0,False)),
        ("max-panels-discard-spare", (3,0,True), "A", (3,0,False)),
        ("addition-keeps-stale-inspection", (1,1,True), "A", (2,1,False)),
        ("discard-drops-panel", (2,0,True), "D", (1,0,False)),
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



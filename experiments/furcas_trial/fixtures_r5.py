"""Furcas blind functional holdout; standard-library-only fixture builder."""
import json
from collections import deque
from pathlib import Path

SEEDS = (2473, 2683, 2903)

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

# Gift counter (offline fictional point-of-sale display): stock [0,3],
# printed receipts [0,2]; deferred receipt flag not displayed.
def gift_counter(s,e):
    stock,printed,pending=s
    if e=="S" and stock: return stock-1,printed,True
    if e=="L" and stock<3: return stock+1,printed,pending
    if e=="P" and pending: return stock,min(2,printed+1),False
    if e=="C": return stock,printed,False
    return s

# Marble maze board game: scored balls [0,3] and gate switch are shown,
# presence of staged marble is not shown.
def marble_maze(s,e):
    score,gate,staged=s
    if e=="L": return score,gate,True
    if e=="T": return score,not gate,staged
    if e=="P" and gate and staged: return min(3,score+1),gate,False
    if e=="C": return 0,gate,staged
    if e=="E": return score,gate,False
    return s

# Simulated weather display: reported bucket [0,2], pause switch shown;
# pending bucket [0,2] internal until refresh.
def weather_display(s,e):
    shown,pause,pending=s
    if e in "LMH": return shown,pause,"LMH".index(e)
    if e=="T": return shown,not pause,pending
    if e=="R" and not pause: return pending,pause,pending
    if e=="D" and not pause: return 0,pause,pending
    return s

def display(state): return state[:2]

DEFS=[
    ("gift-counter", "SLPC", (2,0,False), gift_counter, display, [
        ("sale-loses-pending-receipt", (2,1,False), "S", (1,1,False)),
        ("stock-load-discards-pending", (1,0,True), "L", (2,0,False)),
        ("cancel-retains-pending", (0,0,True), "C", (0,0,True)),
        ("printing-double-increments", (2,0,True), "P", (2,2,False)),
        ("empty-sale-changes-stock", (0,1,False), "S", (1,1,False)),
    ]),
    ("marble-maze", "LTPCE", (0,False,False), marble_maze, display, [
        ("closed-release-discards-marble", (1,False,True), "P", (1,False,False)),
        ("score-clear-discards-marble", (1,True,True), "C", (0,True,False)),
        ("loading-also-toggles-gate", (1,True,False), "L", (1,False,True)),
        ("gate-toggle-clears-score", (2,True,False), "T", (0,False,False)),
        ("release-retains-marble", (1,True,True), "P", (2,True,True)),
    ]),
    ("weather-display", "LMHTRD", (0,False,0), weather_display, display, [
        ("pause-toggle-discards-buffered-reading", (1,True,2), "T", (1,False,0)),
        ("paused-refresh-corrupts-buffer", (2,True,1), "R", (2,True,2)),
        ("reset-also-clears-pending", (1,False,2), "D", (0,False,0)),
        ("refresh-does-not-show-reading", (0,False,2), "R", (0,False,2)),
        ("sample-updates-display-early", (2,True,2), "L", (0,True,0)),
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


"""Blind multi-actor functional holdout; standard-library-only fixture builder."""
import json
from collections import deque
from pathlib import Path

SEEDS = (6101, 6221, 6343)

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

# Instrument stand in a play rehearsal. Holder is internal; the display
# shows whether a case is out, number of loans, and whether tune-check has
# happened. Only effects on the theatrical checkout fixture are modeled.
def rehearsal(s,e):
    holder,loans,tuned=s
    actor=1 if e in "AaX" else 2
    if e in "AB" and not holder: return actor,min(2,loans+1),False
    if e in "ab" and holder==actor: return 0,loans,False
    if e in "XY" and holder==actor: return holder,loans,True
    return s

def rehearsal_view(s):
    holder,loans,tuned=s
    return bool(holder),loans,tuned

# Cooking prep tickets on the counter. A/B/C enqueue the calling cook's
# non-duplicate ticket when space remains, a/b/c finish their own prep,
# X/Y/Z withdraw a ticket for replanning (not a completion).
def prep_tickets(s,e):
    pending,done=s
    bit=1 << ("ABC".index(e) if e in "ABC" else "abc".index(e) if e in "abc" else "XYZ".index(e))
    if e in "ABC" and pending.bit_count()<2: return pending|bit,done
    if e in "abc" and pending&bit: return pending^bit,min(2,done+1)
    if e in "XYZ" and pending&bit: return pending^bit,done
    return s

def prep_view(s):
    return s[0].bit_count(),s[1]

ACTORS={
    "rehearsal-instrument": {**dict.fromkeys("AaX","Viola"),**dict.fromkeys("BbY","Cello")},
    "kitchen-prep-tickets": {**dict.fromkeys("AaX","Ari"),**dict.fromkeys("BbY","Bo"),**dict.fromkeys("CcZ","Cai")},
}

DEFS=[
    ("rehearsal-instrument", "ABabXY", (0,0,False), rehearsal, rehearsal_view, [
        ("second-loan-posted-to-previous-player", (0,1,False), "B", (1,2,False)),
        ("competing-loan-switches-holder", (1,1,True), "B", (2,1,True)),
        ("wrong-player-tune-check-posts", (2,2,False), "X", (2,2,True)),
        ("return-erases-loan-total", (1,2,True), "a", (0,1,False)),
        ("duplicate-loan-inflates-total", (2,1,False), "B", (2,2,False)),
    ]),
    ("kitchen-prep-tickets", "ABCabcXYZ", (0,0), prep_tickets, prep_view, [
        ("full-counter-reassigns-ticket", (3,0), "C", (5,0)),
        ("withdraw-preserves-wrong-ticket", (6,1), "Y", (2,1)),
        ("completion-counts-twice", (5,0), "c", (1,2)),
        ("inactive-cook-closes-other-ticket", (6,0), "a", (2,1)),
        ("duplicate-enqueue-erases-completions", (1,2), "A", (1,0)),
    ]),
]

def fixtures():
    tasks,cases = {},{}
    for key,events,start,fn,show,variants in DEFS:
        m = table(events,start,fn,show)
        tasks[key] = {"alphabet":events, "model":m, "actors":ACTORS[key]}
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



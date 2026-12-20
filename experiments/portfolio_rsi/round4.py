"""Compare anonymous generation and guided generation at the same 14 x 12 budget."""
import json
from collections import Counter
from itertools import combinations
from pathlib import Path
from random import Random
from casebook import CASES, compile_card
from card_rsi import covering, windows
from exam import HERE, PLANS, SEEDS, TRIALS, conjuration, machine
from workflow_prior import OPTIONAL, PRIOR

def alias(c):
    pool = machine.sample_pool(c)
    names = {n: f"c{i}" for i,n in enumerate(pool["commands"],1)}
    a = dict(pool, commands={names[k]:v for k,v in pool["commands"].items()})
    return names,a

def guided_motifs(stages, optional, depth):
    variants = []
    for n in range(len(optional)+1):
        for excluded in combinations(optional,n):
            route = tuple(a for a in stages if a not in excluded)
            if route:
                variants.append(route)
    windows_ = (route[i:] for route in variants for i in range(1,len(route)))
    return list(dict.fromkeys(v for v in variants + list(windows_) if 2<=len(v)<=depth))

def linear_decks(pool,n,seed,prior=(),optional=(),mode="anonymous"):
    base = covering(pool,n,seed,4)
    if mode=="baseline":
        return base
    max_steps=pool["max_steps"]
    events=tuple(pool["commands"])
    rs=Random(seed+700)
    updated=[tuple(a[0] for a in p["ops"]) for p in base]
    limit=(0 if mode=="baseline" else {"anonymous":3,"guided":5,"guided_wide":8}[mode])
    def clips(path): return windows(path,min(max_steps,6))
    all_counts=Counter(x for p in updated for x in clips(p))
    def cost(path):
        return sum((5 if k<=3 else 2) for k,w in clips(path) if all_counts[k,w]==1)
    slots=sorted(range(n),key=lambda j:(cost(updated[j]),j))[:limit]
    if mode=="anonymous":
        motif=[]
        for _ in range(len(slots)*100):
            o=list(events)
            rs.shuffle(o)
            a=tuple(o)
            o2=list(events)
            rs.shuffle(o2)
            motif.append((a+tuple(o2))[:max_steps])
    else:
        motif=guided_motifs(prior,optional,max_steps)
    if not motif:
        return base
    vacant=slots[:]
    for j in slots:
        for w in clips(updated[j]):
            all_counts[w]-=1
    for j in slots:
        def score(m):
            return (sum((2 if k<=2 else 6 if k>=4 else 4) for k,w in clips(m) if all_counts[k,w]==0),
                    len(m))
        # Padding with old tail preserves useful continuations without moving the
        # focus sequence away from a clean start.
        chosen=max(motif,key=score)
        if all_counts[len(chosen),chosen]>0 and len(chosen)<=6:
            continue
        p=(chosen+updated[j])[:max_steps]
        updated[j]=p
        all_counts.update(clips(p))
        vacant.remove(j)
    for j in vacant:
        all_counts.update(clips(updated[j]))
    return [dict(init=p["init"],ops=[[name,{}] for name in updated[j]]) for j,p in enumerate(base)]

def decode(c,name,seed,mode):
    names,pool=alias(c)
    ordered=tuple(names[e] for e in PRIOR[name]) if mode.startswith("guided") else ()
    optional=tuple(names[e] for e in OPTIONAL[name]) if mode.startswith("guided") else ()
    back={v:k for k,v in names.items()}
    out=linear_decks(pool,PLANS,seed,ordered,optional,mode)
    assert len(out)==PLANS and all(machine.valid_plan(pool,p) for p in out)
    return [machine.as_input(dict(p,ops=[[back[e],a] for e,a in p["ops"]])) for p in out]

def calc():
    modes=("baseline","anonymous","guided","guided_wide")
    data={}
    for name,card in CASES.items():
        impl=compile_card(card)
        c,correct=impl()
        row={}
        for mode in modes:
            plans=[decode(c,name,s,mode) for s in SEEDS]
            def score(funcs):
                return [machine.quick_judge(c,funcs,TRIALS,p,conjuration._type_check,seed=s)[0]
                        for s,p in zip(SEEDS,plans)]
            assert not any(score(correct)),(name,mode)
            row[mode]=[score(impl(j)[1]) for j in range(len(card["facts"]))]
        print(name,{mode:sum(all(x) for x in r) for mode,r in row.items()},flush=True)
        data[name]=row
    summary={}
    for mode in modes:
        gains,losses=[],[]
        for name,row in data.items():
            for j,(a,b) in enumerate(zip(row["baseline"],row[mode])):
                if all(b) and not all(a): gains.append([name,j])
                losses.extend([[name,j,s] for s,(old,new) in enumerate(zip(a,b)) if old and not new])
        summary[mode]={"score":sum(all(x) for row in data.values() for x in row[mode]),"gains":gains,"losses":losses}
    return {"details":data,"summary":summary}

if __name__=="__main__":
    result=calc()
    existing=json.loads((HERE/"casebook-rsi.json").read_text())
    assert all(v["baseline"]==existing["data"][name]["4"] for name,v in result["details"].items())
    (HERE/"round4-results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(result["summary"],flush=True)

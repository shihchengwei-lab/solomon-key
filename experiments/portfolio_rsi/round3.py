"""Third forward round: cover different one-field changes without reading the fault bank."""
from copy import deepcopy
from itertools import product
from hypothesis import strategies as st
from exam import HERE, load, machine, conjuration, SEEDS, TRIALS
from round2 import contender as previous, measure

def candidate(pool,n,seed):
    old=previous(pool,n,seed)
    dims={}
    for name, options in pool["commands"].items():
        for args in options:
            for field, values in args.items():
                if not (isinstance(values,list) and len(values)==2 and all(isinstance(x,list) for x in values)):
                    continue
                a,b=values
                if len(a)!=len(b): continue
                different=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
                if len(different)==1:
                    dims.setdefault((name,field,different[0]),[name,args])
    if not dims or pool["max_steps"]<1:
        return old
    new=deepcopy(old)
    used=set()
    for init,atom in product(pool["init"],dims.values()):
        if any(p["init"]==init and p["ops"][:1]==[atom] for p in new):
            continue
        options=[i for i,p in enumerate(old) if i not in used and p["init"]==init and
                 p["ops"][:1] not in [[x] for x in dims.values()]]
        if not options or len(used)>=n//2:
            break
        j=min(options,key=lambda i:(len({repr(x) for x in old[i]["ops"]}),-i))
        # Start the contrast from clean state. Follow with a prior sequence to
        # retain behavioral diversity, but let the frozen judge measure losses.
        new[j]["ops"]=([atom]+old[j]["ops"])[:pool["max_steps"]]
        used.add(j)
    return new

def same_non_batch_decks():
    for name in ("paimon","iceberg"):
        mod=load(HERE/f"{name}.py")
        for s in SEEDS:
            assert plans(previous,mod,s)==plans(candidate,mod,s),name

if __name__=="__main__":
    import json
    same_non_batch_decks()
    results={}
    for name in ("original","expanded"):
        h=load(HERE/"hudi.py")
        if name=="expanded":
            h.COMMANDS=dict(h.COMMANDS,merge={"rows":st.sampled_from(
                h.BATCHES+[[h.A,h.row("p","b",None)],[h.B,h.row("p","b","")]])})
        a,b=measure(h,previous),measure(h,candidate)
        loss=[(k,s) for k in a if k!="None" for s,(x,y) in enumerate(zip(a[k],b[k])) if x and not y]
        new=[k for k in a if k!="None" and all(b[k]) and not all(a[k])]
        assert not any(a["None"]+b["None"])
        results[name]={"baseline":a,"candidate":b,"gains":new,"losses":loss,
                       "scores":[sum(all(x) for x in r.values()) for r in (a,b)]}
        print(name,results[name]["scores"],new,loss,flush=True)
    (HERE/"round3.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")

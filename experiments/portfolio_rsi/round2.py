"""Second iteration: repair an absent input dimension, then test empty-state observations."""
from copy import deepcopy
from hypothesis import strategies as st
from pathlib import Path
import json
from exam import HERE, load, plans, machine, conjuration, SEEDS, TRIALS, legacy

champion=load(HERE/"candidate_d.py").plan_sequences

def contender(pool,n,seed):
    old=champion(pool,n,seed)
    if not any(isinstance(v,dict) for options in pool["commands"].values() for args in options for v in args.values()):
        return old
    bool_calls=[[k,args] for k,vals in pool["commands"].items() for args in vals
                if len(args)==1 and all(isinstance(v,bool) for v in args.values())]
    if not bool_calls or not pool["init"] or pool["max_steps"]<1:
        return old
    out=deepcopy(old)
    picks=[]
    for i in pool["init"]:
        for command in bool_calls:
            if any(r["init"]==i and r["ops"][:1]==[command] for r in out):
                continue
            picks.append((i,command))
    # Eliminate the shortest/simplest sequence serving the same init before using another slot.
    used=set()
    for i,act in picks:
        choices=[j for j,r in enumerate(old) if r["init"]==i and j not in used and
                 r["ops"][:1] not in [[x] for x in bool_calls]]
        if not choices:
            continue
        j=min(choices,key=lambda j:(len({repr(a) for a in old[j]["ops"]}),-j))
        out[j]["ops"]=([act]+old[j]["ops"])[:pool["max_steps"]]
        used.add(j)
    return out

def measure(c,gen):
    decks=[plans(gen,c,s) for s in SEEDS]
    return {str(fault):[machine.quick_judge(c,c.implementation(fault),TRIALS,d,conjuration._type_check,seed=s)[0]
                        for d,s in zip(decks,SEEDS)] for fault in (None,*c.FAULTS)}

def main():
    frozen={n:load(HERE/f"{n}.py") for n in ("hudi","paimon","iceberg")}
    h2=load(HERE/"hudi.py")
    h2.COMMANDS=dict(h2.COMMANDS,merge={"rows":st.sampled_from(
        h2.BATCHES+[[h2.A,h2.row("p","b",None)], [h2.B,h2.row("p","b","")]])})
    data={}
    for name, mod in (frozen | {"hudi_expanded":h2}).items():
        a,b=measure(mod,champion),measure(mod,contender)
        assert not any(a["None"]+b["None"])
        gain=[f for f in a if all(b[f]) and not all(a[f])]
        loss=[(f,s) for f in a for s,(x,y) in enumerate(zip(a[f],b[f])) if x and not y]
        data[name]={"a":a,"b":b,"gain":gain,"loss":loss,
                    "board":[sum(all(x) for x in v.values()) for v in (a,b)]}
        print(name,data[name]["board"], gain, loss,flush=True)
    legacy_ok=legacy(contender)
    Path(__file__).with_name("round2.json").write_text(json.dumps({"domains":data,"legacy":legacy_ok},indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":
    main()

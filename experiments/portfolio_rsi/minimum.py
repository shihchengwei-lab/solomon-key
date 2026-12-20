"""Small reference-vs-mutant search. Generated witnesses are not planner scores."""
from collections import deque
import json
from pathlib import Path
from exam import HERE, machine, load
from witnesses import exact_status, conjuration

def remember(s):
    return repr(s)

def first_difference(mod, fault, depth=4, limit=14000):
    good, bad = mod.implementation(),mod.implementation(fault)
    pool=machine.sample_pool(mod)
    ops=[(k,args) for k,vals in pool["commands"].items() for args in vals]
    query=mod.QUERIES[0]
    queue=deque((init,good["start"](**init),bad["start"](**init),[]) for init in pool["init"])
    seen=set()
    while queue:
        init,a,b,path=queue.popleft()
        key=(remember(init), remember(a),remember(b))
        if key in seen:
            continue
        seen.add(key)
        if len(seen)>limit:
            return {"status":"state_budget"}
        if len(path)>=depth:
            continue
        for name,args in ops:
            aa,x=good[name](a,**args)
            bb,y=bad[name](b,**args)
            steps=path+[(name,args)]
            if x!=y or good[query](aa)!=bad[query](bb):
                seq={"init":init,"ops":steps}
                assert exact_status(mod,good,seq)
                assert not exact_status(mod,bad,seq)
                return {"status":"witness","init":init,"ops":steps}
            queue.append((init,aa,bb,steps))
    return {"status":"no_witness_within_bound"}

if __name__=="__main__":
    data={}
    for name in ("hudi","paimon"):
        model=load(HERE/f"{name}.py")
        cases={k:first_difference(model,k) for k in model.FAULTS}
        print(name,{k:(len(v["ops"]) if "ops" in v else v["status"]) for k,v in cases.items()},flush=True)
        data[name]=cases
    # This shape was missing from the original generated input domain. Keep the sealed
    # gate intact and record this as a separate direct control for a future exam.
    h=load(HERE/"hudi.py")
    inp={"init":{"global_index":False},"ops":[("merge",{"rows":[h.A,h.row("p","b",None)]})]}
    assert exact_status(h,h.implementation(),inp),inp
    assert not exact_status(h,h.implementation("cross_tenant_conflict"),inp),inp
    data["additional_direct_control"]={"fault":"hudi/cross_tenant_conflict","input":inp}
    Path(__file__).with_name("minimum-witnesses.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

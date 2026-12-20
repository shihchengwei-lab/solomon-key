"""Witness keeper: pack reviewed regression traces, without claiming blind coverage."""
from dataclasses import dataclass
from pathlib import Path
from casebook import CASES, compile_card
from exam import load, HERE
from witnesses import exact_status

@dataclass(frozen=True)
class Packed:
    plans: tuple
    unplaced: tuple

def contains(plan, route):
    return any(plan[i:i+len(route)]==route for i in range(len(plan)-len(route)+1))

def pack(routes,max_plans=14,max_steps=12):
    """Longest-first containment and suffix/prefix packing, with explicit overflow."""
    if max_plans<0 or max_steps<0:
        raise ValueError("negative budget")
    prepared=sorted({tuple(r) for r in routes},key=lambda v:(-len(v),v))
    plans=[]
    missing=[]
    for route in prepared:
        if any(contains(p,route) for p in plans):
            continue
        choices=[]
        for i,p in enumerate(plans):
            overlap=next((j for j in range(min(len(p),len(route)),0,-1) if p[-j:]==route[:j]),0)
            combined=p+route[overlap:]
            if len(combined)<=max_steps:
                choices.append((len(combined),i,combined))
        if choices:
            _,i,combined=min(choices)
            plans[i]=combined
        elif len(plans)<max_plans and len(route)<=max_steps:
            plans.append(route)
        else:
            missing.append(route)
    return Packed(tuple(plans),tuple(missing))

def certify(make, routes, max_plans=14, max_steps=12):
    """Do not trust a subsequence: previous state can alter a verdict."""
    model,correct=make()
    encode=lambda route:{"init":{},"ops":[(e,{}) for e in route]}
    packed=pack(routes,max_plans,max_steps)
    if packed.unplaced:
        raise ValueError(f"cannot fit {len(packed.unplaced)} witness traces")
    accepted=[p for p in packed.plans if exact_status(model,correct,encode(p))]
    # Each fault's standalone witness must still fail the same frozen judge.
    repairs=0
    for i,route in enumerate(routes):
        faulty=make(i)[1]
        if any(not exact_status(model,faulty,encode(p)) for p in accepted):
            continue
        route=tuple(route)
        if len(accepted)>=max_plans or len(route)>max_steps:
            raise ValueError(f"witness {i} cannot survive packing inside budget")
        if not exact_status(model,correct,encode(route)) or exact_status(model,faulty,encode(route)):
            raise ValueError(f"witness {i} does not discriminate")
        accepted.append(route)
        repairs+=1
    return accepted,repairs

def evaluate():
    checks=[]
    for name, spec in CASES.items():
        accepted,repairs=certify(compile_card(spec),[r for r,_,_ in spec["facts"]])
        if name=="iceberg_ack":
            assert repairs==1, "a shorter trace needs its own fresh state"
        checks.append((name,len(spec["facts"]),len(accepted),max(map(len,accepted)),repairs))
    assert pack([["a","b","c"]],1,2).unplaced == (("a","b","c"),)
    assert pack([["a"],["b"]],1,1).unplaced == (("b",),)
    assert pack([["a","b"],["b","c"]],1,3).plans == (("a","b","c"),)
    return checks

if __name__=="__main__":
    print(evaluate())

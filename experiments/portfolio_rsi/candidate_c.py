"""Short contrast traces: cross nested near-neighbors with initial conditions."""
from copy import deepcopy
from itertools import cycle
from goetia.hunters.vassago_machine_v2 import plan_sequences as incumbent

def comparisons(x):
    if isinstance(x,dict):
        for v in x.values():
            yield from comparisons(v)
    elif isinstance(x,list):
        rows=[r for r in x if isinstance(r,list)]
        for i,a in enumerate(rows):
            for b in rows[i+1:]:
                if len(a)==len(b):
                    yield (sum(a0!=b0 for a0,b0 in zip(a,b)),a,b)

def plan_sequences(pool,n,seed):
    old=incumbent(pool,n,seed)
    if n<2 or pool["max_steps"]<2:
        return old
    init=pool["init"]
    atoms=[[k,a] for k,vals in pool["commands"].items() for a in vals]
    nested=[(len(c),atom) for atom in atoms if (c:=list(comparisons(atom[1]))) and any(d==1 for d,_,_ in c)]
    if not nested or not init:
        # Map-valued arguments benefit from observing before setup, then at both sides
        # of a state change. Keep scalar legacy pools byte-for-byte unchanged.
        structured=[a for a in atoms if any(isinstance(v,dict) for v in a[1].values())]
        readers=[a for a in atoms if any(isinstance(v,bool) for v in a[1].values())]
        empty=[a for a in atoms if not a[1]]
        if not (structured and readers and empty and init):
            return old
        patterns=[[r,structured[seed%len(structured)],e,r] for r in readers for e in empty]
        patterns += [[p,p,r] for p in structured[:3] for r in readers]
    else:
        ranked=sorted(nested,key=lambda x:x[0])
        patterns=[[atom] for _,atom in ranked]
    out=deepcopy(old)
    max_slots=min(len(out)//2, max(2, len(init)*2))
    slots=sorted(range(len(out)), key=lambda i:(len({repr(x) for x in out[i]["ops"]}),-i))[:max_slots]
    M=pool["max_steps"]
    for j,(i,pattern) in enumerate(zip(slots,cycle(patterns))):
        out[i]={"init":init[j%len(init)],"ops":pattern[:M]}
    return out

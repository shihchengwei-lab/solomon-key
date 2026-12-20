"""Candidate suffix planner. Uses anonymous pool values rather than case names."""
from copy import deepcopy
from itertools import cycle
from goetia.hunters.vassago_machine_v2 import plan_sequences as incumbent

def nested(args):
    return any(isinstance(x,(list,dict)) for x in args.values())

def features(x):
    if isinstance(x,dict):
        return {token for v in x.values() for token in features(v)}
    if isinstance(x,(list,tuple)):
        return {token for v in x for token in features(v)} | {("size",len(x))}
    return {(type(x).__name__,x)}

def _patterns(pool, seed):
    cmds = pool["commands"]
    complex_ = [(k,v) for k, vals in cmds.items() for v in vals if nested(v)]
    if not complex_:
        return []
    grouped = [k for k, vals in cmds.items() if any(nested(v) for v in vals)]
    observers = [(k,v) for k,vals in cmds.items() if k not in grouped for v in vals]
    patterns=[]
    # First include structured values containing both an explicit repetition and a different item.
    def diversity(atom):
        k,args=atom
        lists=[v for v in args.values() if isinstance(v,list)]
        repeats=sum(len(v)-len(set(map(repr,v))) for v in lists)
        return (repeats, sum(len(v) for v in lists), len(features(args)))
    ranked = sorted(complex_, key=diversity, reverse=True)
    for j,(k,v) in enumerate(ranked):
        idx=(j+seed)%max(1,len(observers))
        a=[k,v]
        choices=[(other,w) for other, vals in cmds.items() for w in vals if (other,w)!=(k,v) and nested(w)]
        close=max(choices,key=lambda pair:len(features(pair[1])&features(v)), default=(k,v))
        b=list(close)
        observes=[list(observers[idx]),list(observers[(idx+1)%len(observers)])] if observers else []
        patterns.append([a,b,a]+observes+[b,a]+list(reversed(observes))+[a])
    return patterns

def improve(pool, n, seed, reserve=0):
    plans=incumbent(pool,n,seed)
    patterns=_patterns(pool,seed)
    if not patterns:
        return plans
    result=deepcopy(plans)
    M=pool["max_steps"]
    eligible=[]
    for i,p in enumerate(plans):
        ops=p["ops"]
        redundant=any(q["init"]==p["init"] and q["ops"][:len(ops)]==ops and
                      (len(q["ops"])>len(ops) or j<i) for j,q in enumerate(plans))
        if redundant or len(ops)<M:
            eligible.append((i, 0 if redundant else len(ops)))
    if reserve:
        others=[i for i in range(len(plans)) if all(i!=j for j,_ in eligible)]
        others.sort(key=lambda i:(len({repr(x) for x in plans[i]["ops"]}),-i))
        eligible += [(i,0) for i in others[:reserve]]
    for (i,prefix),pattern in zip(eligible, cycle(patterns)):
        tail=(pattern*((M-prefix)//len(pattern)+1))[:M-prefix]
        result[i]["ops"]=plans[i]["ops"][:prefix]+tail
    return result

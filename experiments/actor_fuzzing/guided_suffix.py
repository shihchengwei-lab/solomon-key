"""Propose bounded equal-length continuations for a fixed public prefix."""
from random import Random

from . import causal_suffix


def pool(task, prefix, original, seed, limit=48):
    """Return incumbent first plus up to limit-1 public-model alternatives."""
    if limit < 1 or len(original)>5:
        raise ValueError("require positive limit and suffix length at most five")
    events = list(dict.fromkeys(task["alphabet"]))
    Random(seed).shuffle(events)
    model=task["model"]
    edges,obs=model["edges"],model["observe"]
    shared=task.get("resource_observations") or {}
    end, unresolved=causal_suffix.unresolved(task,prefix)
    count=len(original)
    if not count or limit==1:
        return [original]
    # Per-operation/per-kind earliest detection rather than total aliases.
    bins = {k:i for i,k in enumerate(dict.fromkeys((f[1],kind) for f,_,kind,_ in unresolved))}
    pending = tuple((f,s,bins[f[1],kind],w) for f,s,kind,w in unresolved)
    start=(end,"",pending,(0,)*len(bins),frozenset(),0)
    def visit(node,event,depth):
        state,word,active,hits,observations,visible=node
        nxt=state if event=="." else edges[state][event]
        credit=list(hits)
        remaining=[]
        for mutation,alt,idx,weight in active:
            other=alt if event=="." else causal_suffix._step(edges,alt,event,mutation)
            if obs[other]!=obs[nxt]:
                credit[idx]=max(credit[idx],weight*(6-depth))
            elif other!=nxt:
                remaining.append((mutation,other,idx,weight))
        if event!=".":
            local_same=bool(shared) and all(p[state]==p[nxt] for p in shared.values())
            shape=(event,obs[state]!=obs[nxt],local_same,
                   local_same and obs[state]!=obs[model["start"]])
            observations=observations|{shape}
        return nxt,word+event,tuple(remaining),tuple(credit),observations,visible+(obs[state]!=obs[nxt])

    def score(node, style):
        _,_,waiting,hits,signatures,visible=node
        novelty=sum(hits)
        breadth=sum(x>0 for x in hits)
        shared_count=sum(x[2] for x in signatures)
        configs=((3,4,4),(2,2,10),(1,6,6))
        a,b,c=configs[style]
        return a*novelty+b*breadth+c*shared_count+len(signatures),visible,len(waiting)

    finish=[]
    for style in range(3):
        live=[start]
        for depth in range(1,count+1):
            expanded={}
            for node in live:
                for e in events:
                    nxt=visit(node,e,depth)
                    key=(nxt[0],nxt[2],nxt[3],nxt[4])
                    expanded.setdefault(key,nxt)
            per_state={}
            live=[]
            for node in sorted(expanded.values(),key=lambda n:score(n,style),reverse=True):
                state=node[0]
                if per_state.get(state,0)>=3:
                    continue
                per_state[state]=per_state.get(state,0)+1
                live.append(node)
                if len(live)>=18:
                    break
        finish.append([n[1] for n in live])

    edits=[]
    for i in range(count):
        for j in range(i+1,count):
            swapped=list(original)
            swapped[i],swapped[j]=swapped[j],swapped[i]
            edits.append("".join(swapped))
        for e in events:
            edits.append(original[:i]+e+original[i+1:])
    result={original:None}
    # Interleave styles and edits so no one objective takes all budget.
    queues=[*finish,edits]
    for i in range(max(map(len,queues),default=0)):
        for row in queues:
            if i<len(row):
                result.setdefault(row[i])
            if len(result)==limit:
                return list(result)
    return list(result)

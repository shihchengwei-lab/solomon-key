"""Rank fixed-prefix continuations by replaying public functional alternatives."""
from collections import defaultdict
from fractions import Fraction


def _step(edges, state, event, alternative):
    source, operation, destination = alternative
    return destination if (state,event)==(source,operation) else edges[state][event]


def unresolved(task, prefix):
    """Inject a representable destination and retain only silent prefix replays."""
    model=task["model"]
    edges,observed=model["edges"],model["observe"]
    local=task.get("resource_observations") or {}
    resources=task.get("resources") or {}
    trace=prefix.replace(".","")
    states=[model["start"]]
    for e in trace:
        states.append(edges[states[-1]][e])
    checked={}
    # Earliest visit defines when a persistent operation variant first applies.
    for i,e in enumerate(trace):
        before,after=states[i:i+2]
        target=resources.get(e)
        for bad in edges:
            if bad==after or observed[bad]!=observed[after]:
                continue
            different=[p for p,projection in local.items() if projection[bad]!=projection[after]]
            if bad==before:
                kind,weight="stale",5
            elif len(different)==1 and different[0]!=target:
                kind,weight="peer",7
            elif not different:
                kind,weight=("latent-local" if local else "latent-visible"),4
            else:
                continue
            fault=(before,e,bad)
            if fault in checked:
                continue
            alt=bad
            for j in range(i+1,len(trace)):
                alt=_step(edges,alt,trace[j],fault)
                if observed[alt]!=observed[states[j+1]]:
                    checked[fault]=None
                    break
            else:
                if alt!=states[-1]:
                    checked[fault]=(alt,kind,weight)
                else:
                    checked[fault]=None
    # Preserve distinct source operations, without allowing one huge alias
    # group to flood the capped set.
    groups=defaultdict(list)
    for fault,result in checked.items():
        if result is not None:
            groups[fault[1],result[1]].append((fault,*result))
    alternatives=[]
    for layer in range(8):
        for group in groups.values():
            if layer<len(group):
                alternatives.append(group[layer])
    return states[-1], alternatives[:96]


def rank_options(task,prefix,options):
    end,alternatives=unresolved(task,prefix)
    model=task["model"]
    edges,obs=model["edges"],model["observe"]

    def score(word):
        value, mass={},0
        correct=end
        active=list(alternatives)
        visible,walked=0,set()
        for i,e in enumerate(word.replace(".",""),1):
            walked.add((correct,e))
            nxt=edges[correct][e]
            visible+=obs[nxt]!=obs[correct]
            correct=nxt
            pending=[]
            for fault,state,kind,weight in active:
                state=_step(edges,state,e,fault)
                if obs[state]!=obs[correct]:
                    group=fault[1],kind
                    credit=Fraction(weight,i)
                    value[group]=max(credit,value.get(group,0))
                    mass+=weight
                elif state!=correct:
                    pending.append((fault,state,kind,weight))
            active=pending
        return sum(value.values()),len(value),mass,visible,len(walked)
    return sorted(dict.fromkeys(options),key=score,reverse=True)


def rank(task,prefix,options):
    return next(iter(rank_options(task,prefix,options)),None)

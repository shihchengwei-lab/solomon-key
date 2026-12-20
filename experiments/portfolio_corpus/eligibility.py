"""Separate optimizer-order probe: exercise a late eligible item behind ineligible ones."""
from collections import Counter
from itertools import product

from semantic import rotate,row,spread


def page_probes(pool, layout, workflow, seed, deep=False):
    """Use public group counts, never evaluator outputs or failed witnesses.

    This is deliberately not an Orias requirement: ranking an eligible page
    depends on an ordering rule, not on making the same identity survive a
    change of representation.
    """
    prepare,mode,observe=workflow
    ops=pool["commands"]
    normal=[m for m in ops[mode] if m.get("optimized") is False]
    fast=[m for m in ops[mode] if m.get("optimized") is True]
    edge=[]
    other=[]
    depths={}
    for init,s,left,right,q in product(pool["init"],ops[prepare],normal,fast,ops[observe]):
        counts=Counter(k for shard in layout[s["layout"]] for k in shard)
        qualifies=[counts[k]==q["wanted"] for k in sorted(counts)]
        goal=q["offset"]+q["limit"]
        enough=sum(qualifies)>=goal
        prefix_fewer=sum(qualifies[:goal])<goal
        trace=row(init,(prepare,s),(mode,left),(observe,q),(mode,right),(observe,q))
        band=(enough,prefix_fewer,bool(q["offset"]))
        (edge if enough and prefix_fewer else other).append((band,trace))
        if enough:
            # Distance between the ordinary requested page width and where
            # the last eligible group lies in the unfiltered source order.
            # This uses source layout only, not outputs from either evaluator.
            last_rank=[i for i,ok in enumerate(qualifies,1) if ok][goal-1]
            depths.setdefault((last_rank-goal,last_rank),[]).append(trace)
    primary=spread(edge,seed)
    remaining=spread(other,seed)
    if deep and depths:
        deepest=rotate(depths[max(depths)],seed)
        return deepest[:1]+primary[:1]+remaining[:1]+deepest[1:]+primary[1:]+remaining[1:]
    return primary[:2]+remaining[:1]+primary[2:]+remaining[1:]


def snapshot_paths(pool, workflow, metadata, seed):
    """Cross a past/rebuilt physical snapshot with the same public predicate."""
    load,change,observe=workflow
    ops=pool["commands"]
    mode=metadata["execution"]["dimension"]
    labels=metadata["selection"]["dimension"]
    opts=ops[observe]
    stable=[a for a in opts if a[mode] is False]
    early=[a for a in opts if a[mode] is True]
    changing=[]
    normal=[]
    for initial,pop,ch,left,right,rep in product(pool["init"],ops[load],ops[change],stable,early,ops["rewrite"]):
        if left[labels] != right[labels]:
            continue
        stages=[(load,pop),(change,ch),(observe,left),(observe,right),
                ("rewrite",rep),(observe,left),(observe,right)]
        item=((left[labels],repr(pop)),row(initial,*stages))
        (normal if left[labels]=="all" else changing).append(item)
    return spread(changing,seed)[:2]+spread(normal,seed)[:1]

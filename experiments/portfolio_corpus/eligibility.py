"""Separate optimizer-order probe: exercise a late eligible item behind ineligible ones."""
from collections import Counter
from itertools import product

from semantic import rotate,row,spread


def page_probes(pool, layout, workflow, seed):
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
    for init,s,left,right,q in product(pool["init"],ops[prepare],normal,fast,ops[observe]):
        counts=Counter(k for shard in layout[s["layout"]] for k in shard)
        qualifies=[counts[k]==q["wanted"] for k in sorted(counts)]
        goal=q["offset"]+q["limit"]
        enough=sum(qualifies)>=goal
        prefix_fewer=sum(qualifies[:goal])<goal
        trace=row(init,(prepare,s),(mode,left),(observe,q),(mode,right),(observe,q))
        band=(enough,prefix_fewer,bool(q["offset"]))
        (edge if enough and prefix_fewer else other).append((band,trace))
    primary=spread(edge,seed)
    remaining=spread(other,seed)
    return primary[:2]+remaining[:1]+primary[2:]+remaining[1:]

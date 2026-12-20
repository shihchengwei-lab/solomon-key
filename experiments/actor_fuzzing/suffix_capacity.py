"""Exact label-aware upper bound for the open R26 suffix budget, not a planner."""
import json
from functools import lru_cache
from pathlib import Path

from . import r26_holdout, r28_train, suffix_ab


def evaluate():
    tasks, panels = r26_holdout.fixtures()
    saved = json.loads(Path(__file__).with_name("invariant-result.json").read_text())["trials"]
    rows=[]
    for key,task in tasks.items():
        variants=[v for v in panels[key] if v["family"] is not None]
        family={v["family"]:1<<i for i,v in enumerate(variants)}
        tables=[task["model"],*[v["model"] for v in variants]]
        start=tuple(t["start"] for t in tables)
        def advance(state,event):
            result=[]
            current=tables[0]["edges"][state[0]][event]
            result.append(current)
            expected=tables[0]["observe"][current]
            for old,table in zip(state[1:],tables[1:]):
                new=None if old is None else table["edges"][old][event]
                result.append(new if new is not None and table["observe"][new]==expected else None)
            return tuple(result)
        def mask(state):
            return sum(1<<i for i,s in enumerate(state[1:]) if s is None)
        @lru_cache(maxsize=None)
        def reachable(state,width):
            if width==0:
                return frozenset({mask(state)})
            result=set()
            for e in task["alphabet"]:
                result.update(reachable(advance(state,e),width-1))
                if (1<<len(variants))-1 in result:
                    # A full mask dominates every subset at this slot.
                    return frozenset({(1<<len(variants))-1})
            return frozenset(m for m in result if not any(m != n and (m & n)==m for n in result))
        for row in saved:
            if row["workflow"]!=key:
                continue
            required=sum(family[f] for f in row["actors"]["hits"])
            result={}
            for width in (3,4,5,6):
                candidates={0}
                for trace in row["actors"]["deck"]:
                    word=trace.replace(".","")
                    size=min(width,len(word)-1)
                    prefix=word[:-size] if size else word
                    state=start
                    for e in prefix:
                        state=advance(state,e)
                    masks=reachable(state,size)
                    candidates={x | y for x in candidates for y in masks}
                result[str(width)]=max(x.bit_count() for x in candidates if x&required==required)
            rows.append({"workflow":key,"seed":row["seed"],"original":required.bit_count(),
                         "oracle_all_equal_length_endings":result})
    public=r28_train.data()
    capped=sum(suffix_ab.maximum(slots,set().union(*(prior|labels[0] for _,_,_,labels,prior in slots)))
               for g in tasks for _,slots in public[g])
    return {"opened_only":True,"rows":rows,"sampled_pool_k3":capped,
            "all":{str(k):sum(r["oracle_all_equal_length_endings"][str(k)] for r in rows) for k in (3,4,5,6)},
            "total":sum(r["original"] for r in rows),"opportunities":36}


if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2,ensure_ascii=False))

"""R26 opened preflight for a fixed-length guided or random tail pool."""
import json
from . import guided_suffix, r28_train, suffix_ab, suffix_controls, suffix_guard_ab


def random_pool(task,prefix,original,seed):
    from random import Random
    rng=Random(seed)
    found={original:None}
    events=tuple(task["alphabet"])
    limit=min(48,len(events)**len(original))
    while len(found)<limit:
        found.setdefault("".join(rng.choice(events) for _ in original),None)
    return list(found)


def evaluate():
    workflows={"tabletop-weather-vanes","toy-chalk-signs"}
    result={}
    for name,pool in (("random",random_pool),("guided",guided_suffix.pool)):
        data=r28_train.data(5,pool,workflows)
        arms=suffix_controls.measure(data)
        guard=suffix_guard_ab.measure(data)
        ceiling=sum(suffix_ab.maximum(rows,set().union(*(prior|labels[0] for _,_,_,labels,prior in rows)))
                    for workflows_rows in data.values() for _,rows in workflows_rows)
        result[name]={
            "counts":{**arms["totals"], "shared_guard":guard["guarded"], "total":36},
            "lost":{**{arm:sum(len(row["lost"][arm]) for row in arms["rows"]) for arm in arms["totals"]},
                    "shared_guard":guard["lost"]},
            "oracle_preserve":ceiling,"trials":arms["rows"],"guard_trials":guard["rows"],
        }
    return {"opened_only":True,"max_suffix_length":5,"max_options_after_prefix":48,"results":result}


if __name__=="__main__":
    print(json.dumps(evaluate(),ensure_ascii=False,indent=2))

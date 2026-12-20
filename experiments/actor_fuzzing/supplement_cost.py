"""Opened cost study, not a changed upgrade gate or a blind planner."""
import json
from importlib import import_module
from pathlib import Path

from . import r28_train


def measure():
    home=Path(__file__).parent
    results = dict(zip((13,14,15,16,17,18,19,20,21,22,23,24,26),
        ("semantic","constructive","risk","beam","learned","strata","global","witness",
         "obligations","obligations-repeat","exact","global-exact","invariant")))
    output=[]
    for number,label in results.items():
        tasks,panels=import_module(f".r{number}_holdout",__package__).fixtures()
        saved=json.loads((home/f"{label}-result.json").read_text())["trials"]
        scores={str(k):0 for k in (0,2,4,6,14)}
        upper=dict(scores)
        for row in saved:
            key=row["workflow"]
            variants=[v for v in panels[key] if v["family"] is not None]
            ref=tasks[key]["model"]
            old=set(row["actors"]["hits"])
            ids={v["family"]:1<<i for i,v in enumerate(variants)}
            hit=[sum(ids[v["family"]] for v in variants
                     if r28_train.observe(v["model"],word.replace(".","")) !=
                        r28_train.observe(ref,word.replace(".","")))
                 for word in row["suffix_deck"]["deck"]]
            base=sum(ids[f] for f in old)
            prefix=base
            best={base:0}
            scores["0"]+=len(old)
            upper["0"]+=len(old)
            for i,route in enumerate(hit,1):
                prefix |= route
                for mask,n in list(best.items()):
                    case=mask | route
                    best[case]=min(best.get(case,15),n+1)
                if str(i) in scores:
                    scores[str(i)]+=prefix.bit_count()
            for k in upper:
                if k!="0":
                    upper[k]+=max(mask.bit_count() for mask,n in best.items() if n<=int(k))
        output.append({"round":number,"ordered_extra_routes":scores,"oracle_extra_routes":upper})
    return {"opened_only":True,"description":"Keep all R1 routes; append at most k original R6 routes per workflow/seed.",
            "panels":output}


if __name__=="__main__":
    print(json.dumps(measure(),indent=2,ensure_ascii=False))

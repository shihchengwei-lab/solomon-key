"""Matched-pool replay on public data; regression development only."""
import json
from . import r28_train, suffix_shared_guard


def measure(grouped):
    report = []
    for workflow, cases in grouped.items():
        for seed, rows in cases:
            a=set()
            b=set()
            changed=0
            task=rows[0][0]
            picked=suffix_shared_guard.select(task,[r[1] for r in rows],[r[2] for r in rows])
            for (_,_,options,labels,prior),candidate in zip(rows,picked):
                if len(candidate)!=len(options[0]) or None in prior or any(None in s for s in labels):
                    raise ValueError("invalid suffix budget or correct-control mismatch")
                changed+=candidate!=options[0]
                a.update(prior | labels[0])
                b.update(prior | labels[options.index(candidate)])
            report.append({"workflow":workflow,"seed":seed,"original":len(a),
                           "guarded":len(b),"swaps":changed,"gained":sorted(b-a),"lost":sorted(a-b)})
    return {"opened_public_panels_only":True,"rows":report,
            "total":len(report)*6,
            "original":sum(x["original"] for x in report),
            "guarded":sum(x["guarded"] for x in report),
            "gained":sum(len(x["gained"]) for x in report),
            "lost":sum(len(x["lost"]) for x in report)}


if __name__ == "__main__":
    print(json.dumps(measure(r28_train.data()),ensure_ascii=False,indent=2))

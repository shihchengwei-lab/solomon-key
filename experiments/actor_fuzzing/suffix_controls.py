"""Run fixed-prefix model-only controls on the same opened matched pools."""
import argparse
import json
from . import causal_suffix, r28_train, suffix_dominance


def measure(grouped):
    report = []
    for workflow, cases in grouped.items():
        for seed, rows in cases:
            arms = {"original": set(), "causal": set(), "dominance": set()}
            swaps = {name:0 for name in arms}
            for task,prefix,options,labels,prior in rows:
                assert None not in prior and all(None not in x for x in labels)
                for name, option in zip(arms, (options[0], causal_suffix.rank(task,prefix,options),
                                               suffix_dominance.rank(task,prefix,options))):
                    arms[name].update(prior | labels[options.index(option)])
                    swaps[name] += option != options[0]
            report.append({"workflow":workflow,"seed":seed,
                           "counts":{k:len(v) for k,v in arms.items()}, "swaps":swaps,
                           "lost":{k:sorted(arms["original"]-v) for k,v in arms.items()},
                           "gained":{k:sorted(v-arms["original"]) for k,v in arms.items()}})
    return {"opened_public_panels_only":True, "rows":report,
            "opportunities":len(report)*6,
            "totals":{k:sum(row["counts"][k] for row in report) for k in report[0]["counts"]}}


if __name__ == "__main__":
    print(json.dumps(measure(r28_train.data()),ensure_ascii=False,indent=2))

"""Opened workflow hold-out: keep prefix, suffix pool and test budget fixed."""
import json
from collections import defaultdict
from pathlib import Path

from . import r28, r28_train, suffix_probe


def shape(task):
    """Ignore display/domain labels; preserve transition and observation equality."""
    edges = task["model"]["edges"]
    observe = task["model"]["observe"]
    todo = [task["model"]["start"]]
    numbers = {todo[0]: 0}
    obs_ids, rows = {}, []
    for state in todo:
        exits = []
        for event in task["alphabet"]:
            dst = edges[state][event]
            if dst not in numbers:
                numbers[dst] = len(todo)
                todo.append(dst)
            exits.append(numbers[dst])
        word = repr(observe[state])
        rows.append((obs_ids.setdefault(word, len(obs_ids)), tuple(exits)))
    return tuple(rows)


def training_rows(grouped, names):
    for name in names:
        for _, rows in grouped[name]:
            for task, prefix, pool, labels, _ in rows:
                # Compare matched tails for the same predicate; ignore already
                # visible prefix hits and candidates with no within-slot contrast.
                for family in sorted(set().union(*labels)):
                    present = [family in candidate for candidate in labels]
                    if not all(present):
                        yield task, prefix, pool, present


def maximum(rows, preserve):
    families = sorted(set().union(*(prior | set().union(*labels)
                                   for _,_,_,labels,prior in rows)))
    ids = {f: 1 << i for i,f in enumerate(families)}
    def bits(labels):
        return sum(ids[f] for f in labels)
    possible = {0}
    for _,_,_,labels,prior in rows:
        tails = {bits(prior | ending) for ending in labels}
        possible = {a | b for a in possible for b in tails}
    required = bits(preserve)
    return max(x.bit_count() for x in possible if x & required == required)


def measure(grouped):
    families = defaultdict(list)
    for name, wr in grouped.items():
        families[shape(wr[0][1][0][0])].append(name)
    report = []
    for withheld in families.values():
        allowed = [name for name in grouped if name not in withheld]
        train = list(training_rows(grouped, allowed))
        weights = r28.fit(train)
        for workflow in withheld:
            for seed, rows in grouped[workflow]:
                scores = {name:set() for name in ("original","public_probe","learned")}
                options_seen = 0
                pairs = n_public = n_learned = 0
                choices = []
                for task,prefix,pool,labels,prior in rows:
                    if any(len(s)!=len(pool[0]) for s in pool) or len(prefix)+len(pool[0])>12:
                        raise ValueError("unequal budget in a matched suffix pool")
                    if None in prior or any(None in f for f in labels):
                        raise ValueError("renamed correct control mismatch")
                    top_probe = suffix_probe.rank(task,prefix,pool)
                    probe = pool.index(top_probe)
                    learned_scores = [r28.score(task,prefix,s,weights) for s in pool]
                    learned = max(range(len(pool)),key=learned_scores.__getitem__)
                    order = suffix_probe.rank_options(task,prefix,pool)
                    public_scores = {s: -i for i,s in enumerate(order)}
                    for variant,idx in zip(scores,(0,probe,learned)):
                        scores[variant].update(prior | labels[idx])
                    for key in sorted(set().union(*labels)):
                        pos=[i for i,f in enumerate(labels) if key in f]
                        neg=[i for i,f in enumerate(labels) if key not in f]
                        for i in pos:
                            for j in neg:
                                pairs+=1
                                a,b=public_scores[pool[i]],public_scores[pool[j]]
                                n_public+=(a>b)+.5*(a==b)
                                a,b=learned_scores[i],learned_scores[j]
                                n_learned+=(a>b)+.5*(a==b)
                    options_seen+=len(pool)
                    choices.append({
                        "prefix":prefix, "choices":len(pool),
                        "original":pool[0], "public_probe":pool[probe], "learned":pool[learned],
                        "hits_from_prefix":sorted(prior),
                        "hits_from_ending":{k:sorted(labels[i]) for k,i in zip(scores,(0,probe,learned))},
                    })
                if len(choices)!=14:
                    raise ValueError("expected 14 matched route slots")
                report.append({
                    "workflow":workflow,"seed":seed,"withheld_shape":withheld,
                    "training_rows":len(train),"learned_weights":weights,
                    "pool_options":options_seen,"correct_controls":3,
                    "counts":{k:len(v) for k,v in scores.items()},
                    "hits":{k:sorted(v) for k,v in scores.items()},
                    "lost":{k:sorted(scores["original"]-v) for k,v in scores.items()},
                    "gained":{k:sorted(v-scores["original"]) for k,v in scores.items()},
                    "oracle_same_slots_preserve_original":maximum(rows,scores["original"]),
                    "pairwise":{"pairs":pairs,"public_probe_correct":n_public,"learned_correct":n_learned},
                    "choices":choices,
                })
    return {"opened_public_panels_only":True,"rows":report,
            "workflows":len(grouped),"distinct_public_shapes":len(families),
            "trials":len(report),"opportunities":len(report)*6,
            "totals": {k:sum(row["counts"][k] for row in report)
                       for k in ("original","public_probe","learned")},
            "oracle_same_slots_preserve_original":sum(r["oracle_same_slots_preserve_original"] for r in report)}


if __name__ == "__main__":
    print(json.dumps(measure(r28_train.data()),ensure_ascii=False,indent=2))

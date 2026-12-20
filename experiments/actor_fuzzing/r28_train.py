"""Train/evaluate exclusively on published rounds 13--26."""
import json
from importlib import import_module
from itertools import product
from pathlib import Path
from random import Random

from . import r28

ROUNDS = (13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 26)


def observe(model, word):
    state = model["start"]
    out = []
    for event in word:
        state = model["edges"][state][event]
        out.append(model["observe"][state])
    return out


def data(suffix_steps=3, pool_builder=None, workflows=None):
    allowed = {}
    for number in ROUNDS:
        tasks, panels = import_module(f".r{number}_holdout", __package__).fixtures()
        for name, task in tasks.items():
            allowed[name] = task, panels[name]
    saved = {}
    published = ("semantic", "risk", "learned", "global", "global-exact",
                 "exact", "constructive", "beam", "strata", "obligations",
                 "obligations-repeat", "invariant", "witness")
    for label in published:
        file = Path(__file__).with_name(label + "-result.json")
        if not file.exists():
            continue
        # Only accept known, opened workflow names; no other row is used.
        for row in json.loads(file.read_text()).get("trials", []):
            name = row.get("workflow")
            if name in allowed and "deck" in row.get("actors", {}):
                saved.setdefault((name,row["seed"]), row["actors"]["deck"])
    grouped = {}
    for (name,seed), deck in sorted(saved.items()):
        if workflows is not None and name not in workflows:
            continue
        task, variants = allowed[name]
        rng = Random(seed)
        rows = []
        for word in deck:
            word = word.replace(".", "")
            k = min(suffix_steps,max(0,len(word)-1))
            prefix = word[:-k] if k else word
            tail = word[-k:] if k else ""
            if pool_builder is None:
                options = [''.join(x) for x in product(task["alphabet"],repeat=k) if ''.join(x)!=tail]
                pool = [tail]+rng.sample(options,min(23,len(options)))
            else:
                pool = pool_builder(task,prefix,tail,rng.getrandbits(32))
            if not pool or pool[0]!=tail or any(len(s)!=k or not set(s)<=set(task["alphabet"]) for s in pool):
                raise ValueError("pool changed length, alphabet, or first option")
            expected = observe(task["model"],prefix)
            prior = {v["family"] for v in variants if observe(v["model"],prefix)!=expected}
            labels = []
            for suffix in pool:
                target = observe(task["model"],prefix+suffix)
                new = {v["family"] for v in variants if v["family"] not in prior
                       and observe(v["model"],prefix+suffix)!=target}
                labels.append(new)
            rows.append((task,prefix,pool,labels,prior))
        grouped.setdefault(name,[]).append((seed,rows))
    return grouped


def cross_validate(grouped):
    report = []
    for workflow,held in grouped.items():
        train = [(t,p,s,y) for name,g in grouped.items() if name != workflow
                 for _,rows in g for t,p,s,y,_ in rows]
        trained = r28.fit(train)
        for seed,rows in held:
            totals = {key:set() for key in ("original","heuristic","learned")}
            tested = [0,0,0]
            for task,prefix,pool,labels,prior in rows:
                scores = [r28.score(task,prefix,s,trained) for s in pool]
                bare = [r28.score(task,prefix,s,()) for s in pool]
                a = max(range(len(pool)),key=bare.__getitem__)
                b = max(range(len(pool)),key=scores.__getitem__)
                for key,i in zip(totals,(0,a,b)):
                    totals[key].update(prior | labels[i])
                for i,x in enumerate(labels):
                    for j,y in enumerate(labels):
                        if x and not y:
                            tested[0]+=1
                            tested[1]+=(scores[i]>scores[j])+0.5*(scores[i]==scores[j])
                            tested[2]+=(bare[i]>bare[j])+0.5*(bare[i]==bare[j])
            assert not any(None in hits for hits in totals.values())
            report.append({"workflow":workflow,"seed":seed,"pairwise":tested,
                           "families":{k:len(v) for k,v in totals.items()},
                           "lost_original":sorted(totals["original"]-totals["learned"])})
    return report


if __name__ == "__main__":
    grouped = data()
    report = cross_validate(grouped)
    training = [(t,p,s,y) for g in grouped.values() for _,rows in g for t,p,s,y,_ in rows]
    print(json.dumps({"weights":r28.fit(training),"rows":report},ensure_ascii=False,indent=2))

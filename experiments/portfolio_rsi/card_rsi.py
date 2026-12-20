"""Equal-budget, anonymous event-card generator trial. Does not see route labels or witnesses."""
from collections import Counter
from itertools import islice, permutations
from random import Random
from pathlib import Path
import json
from casebook import CASES, compile_card
from exam import machine, conjuration, incumbent, plans, SEEDS, TRIALS

def windows(seq, depth):
    return {(k, tuple(seq[i:i+k])) for k in range(1,depth+1) for i in range(len(seq)-k+1)}

def covering(pool,n,seed,slots):
    base=incumbent(pool,n,seed)
    if not base or len(pool["init"])!=1 or any(x != [{}] for x in pool["commands"].values()):
        return base
    short=lambda p:[x[0] for x in p["ops"]]
    events=list(pool["commands"])
    length=pool["max_steps"]
    if not events or not length:
        return base
    rng=Random(seed+240)
    deck=[short(x) for x in base]
    # Build candidates without outcome feedback. Whole permutations give precedence
    # variation; adjacent rotations let a tail extend a long prefix.
    source=list(islice(permutations(events),1000))
    rng.shuffle(source)
    ngram= min(6,length)
    options=[]
    for sample in source[:200]:
        second=list(sample)
        rng.shuffle(second)
        options.append(list((sample+tuple(second))*2)[:length])
    for _ in range(120):
        options.append([rng.choice(events) for _ in range(length)])
    for _ in range(min(slots,len(deck))):
        counts=Counter(w for d in deck for w in windows(d,ngram))
        i=min(range(len(deck)), key=lambda j:sum((5 if k<=3 else 1) for k,w in windows(deck[j],ngram) if counts[k,w]==1))
        for w in windows(deck[i],ngram):
            counts[w]-=1
        def score(d):
            return sum((5 if k<=3 else 2) for k,w in windows(d,ngram) if counts[k,w]==0)
        new=max(options,key=score)
        if score(new)<=score(deck[i]):
            break
        deck[i]=new
    return [{"init":pool["init"][0],"ops":[[k,{}] for k in d]} for d in deck]

def evaluate_slots(strategies):
    data={name:{"baseline":[]}|{s:[] for s in strategies} for name in CASES}
    def score(c, f, deck):
        return [machine.quick_judge(c,f,TRIALS,p,conjuration._type_check,seed=s)[0] for s,p in zip(SEEDS,deck)]
    for name, card in CASES.items():
        make=compile_card(card)
        c,correct=make()
        decks={"baseline":[plans(incumbent,c,s) for s in SEEDS]}
        for s in strategies:
            decks[s]=[plans(lambda p,n,seed:covering(p,n,seed,int(s)),c,seed) for seed in SEEDS]
        for variant, pp in decks.items():
            assert not any(score(c,correct,pp)),(name,variant)
            for i in range(len(card["facts"])):
                data[name][variant].append(score(c,make(i)[1],pp))
    return data

if __name__=="__main__":
    data=evaluate_slots(("4","8"))
    summary={}
    for v in ("4","8"):
        gain=[]; loss=[]
        for name,row in data.items():
            for i,(old,new) in enumerate(zip(row["baseline"],row[v])):
                loss.extend((name,i,s) for s,(a,b) in enumerate(zip(old,new)) if a and not b)
                if all(new) and not all(old): gain.append((name,i))
        summary[v]={"gains":gain,"losses":loss,"score":sum(all(s) for row in data.values() for s in row[v])}
    print(summary)
    Path(__file__).with_name("casebook-rsi.json").write_text(json.dumps({"summary":summary,"data":data},indent=2)+"\n",encoding="utf-8")

"""Third exploratory iteration: repeat exactly the same request around a boundary."""
from collections import Counter
from boundary import windows
from neighborhood import plan_neighborhood
from goetia.hunters.vassago_machine_v2 import plan_sequences


def add_repeats(pool, n, seed, workflow=None, neighbors=(), repeat=None):
    base = plan_neighborhood(pool,n,seed,workflow,neighbors)
    if not repeat or not workflow or pool["max_steps"] < 5:
        return base
    op, where = repeat
    cmds = pool["commands"]
    if not cmds.get(op) or not pool["init"]:
        return base
    old = plan_sequences(pool,n,seed)
    counts = Counter(w for row in base for w in windows(row["ops"]))
    ranked = sorted((i for i in range(len(base)) if base[i] == old[i]),
                    key=lambda i: (sum(counts[w] == 1 for w in windows(old[i]["ops"])),
                                   len(windows(old[i]["ops"])), i))
    start, change, finish = workflow
    for j,replace in enumerate(ranked[:min(3,n//4)]):
        def sample(key, stride):
            p = cmds[key]
            return [key,p[(seed+j*stride) % len(p)]]
        first, middle, last, event = sample(start,1),sample(change,2),sample(finish,3),sample(op,5)
        if where == "straddle":
            seq = [first,event,middle,event] + ([] if last == event else [last])
        elif where == "within":
            seq = [first,event,event,middle,last]
        else:
            raise ValueError("unknown repeat timing")
        inits = pool["init"]
        row = {"init": inits[(seed+j) % len(inits)], "ops": seq}
        if row not in base:
            base[replace] = row
    return base

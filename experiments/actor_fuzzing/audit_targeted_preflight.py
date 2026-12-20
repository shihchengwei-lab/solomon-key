from experiments.actor_fuzzing import compare, r23_holdout, r24_holdout, targeted_exact_deck as target
from pathlib import Path
import json
from concurrent.futures import ProcessPoolExecutor


def audit(item):
    round_no, key, seed, actual = item
    bank = r23_holdout if round_no == 23 else r24_holdout
    tasks, _ = bank.fixtures()
    task = tasks[key]
    metrics = {}
    original_repair = target.repair
    def capture(incumbent, masks, required, seed):
        combined = redundant = 0
        for m in masks.values():
            redundant |= combined & m
            combined |= m
        only = required & ~redundant
        forced = [w for w in dict.fromkeys(incumbent) if masks[w] & only]
        metrics.update(pool_size=len(masks), required_mutations=required.bit_count(),
                       forced_routes=len(forced), single_support_mutations=only.bit_count(),
                       incumbent_routes=len(set(incumbent)),
                       possible_novel_mutations=(combined & ~required).bit_count())
        deck=actual
        if not set(deck) <= masks.keys():
            raise ValueError("saved deck outside reconstructed pool")
        metrics["swaps"]=sum(x!=y for x,y in zip(incumbent,deck))
        return deck
    target.repair=capture
    try:
        deck,required,final=target._pack(task,seed)
    finally:
        target.repair=original_repair
    if required & ~final:
        raise ValueError("frozen deck/coverage not replayed")
    return dict(round=round_no,workflow=key,seed=seed,
                new_exact_mutations=(final & ~required).bit_count(),**metrics)

if __name__ == "__main__":
    work=[]
    for n in (23,24):
        data=json.loads(Path(__file__).with_name(f"targeted-r25-open-r{n}.json").read_text())
        for row in data["trials"][:1]:
            work.append((n,row["workflow"],row["seed"],row["targeted_exact_deck"]["deck"]))
    with ProcessPoolExecutor(max_workers=6) as p:
        result=list(p.map(audit,work))
    print(json.dumps(result, indent=2))

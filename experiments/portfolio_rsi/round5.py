"""Contract-guided regression compiler; not an unguided generator.

Inputs: a public workflow sketch and a sealed judge with fault controls.
Output: a small, deterministic supplemental deck, validated by fresh replay.
"""
import json
from itertools import product
from pathlib import Path
from casebook import CASES, compile_card
from exam import HERE, PLANS, SEEDS, TRIALS, machine, conjuration
from round4 import decode, guided_motifs
from witnesses import exact_status
from workflow_prior import OPTIONAL, PRIOR

EXTRA = {
    "prometheus": {
        "source":"https://github.com/prometheus/prometheus/pull/20585",
        "events":["start_firing","evaluation_over_limit","alert_returns","observe_firing_time"],
        "facts":[[["start_firing","evaluation_over_limit","alert_returns","observe_firing_time"],
                  "original_firing_time","firing_timer_restarted"]],
        "prior":("start_firing","evaluation_over_limit","alert_returns","observe_firing_time"),
        "optional":(),
    },
    "concordia": {
        "source":"https://github.com/google-deepmind/concordia/pull/492",
        "events":["load_current_state","offer_rejected_checkpoint","observe_next_action","verify_state"],
        "facts":[[["load_current_state","offer_rejected_checkpoint","observe_next_action"],
                  "uses_original_state","partly_restored_action"],
                 [["load_current_state","offer_rejected_checkpoint","verify_state"],
                  "state_unchanged","state_changed_before_validation"]],
        "prior":("load_current_state","offer_rejected_checkpoint","observe_next_action","verify_state"),
        "optional":("observe_next_action","verify_state"),
    },
}

def minimal(decks, target, cap, conserved):
    """Exact set cover over the finite observed outcomes, preferring reused plans."""
    # (trace, mask, already from incumbent)
    best={0:(0,0,0,())}
    for i,(route,score,old) in enumerate(decks):
        for have,stat in list(best.items()):
            new=have | score
            if new==have or stat[1]>=cap:
                continue
            cand=(stat[0]+(not old),stat[1]+1,stat[2]+len(route),stat[3]+(i,))
            if new not in best or cand<best[new]:
                best[new]=cand
    want=max((m for m in best if m & conserved == conserved),
             key=lambda m:((m & target).bit_count(),-best[m][0],-best[m][1],-best[m][2]))
    return [decks[i][0] for i in best[want][3]],want

def plan_card(name, card, seed):
    make=compile_card(card)
    model,good=make()
    controls=[make(i)[1] for i in range(len(card["facts"]))]
    def encoded(route):
        return machine.as_input({"init":{},"ops":[[e,{}] for e in route]})
    def bits(route):
        p=encoded(route)
        if not exact_status(model,good,p):
            return None
        return sum((1<<i) for i,wrong in enumerate(controls) if not exact_status(model,wrong,p))
    if name in EXTRA:
        from exam import plans,incumbent
        old=plans(incumbent,model,seed)
        stages,optional=card["prior"],card["optional"]
    else:
        old=decode(model,name,seed,"baseline")
        stages,optional=PRIOR[name],OPTIONAL[name]
    old_routes={tuple(k for k,_ in p["ops"]) for p in old}
    base=0
    decks=[]
    for r in sorted(old_routes):
        b=bits(r)
        if b is not None:
            base |= b
            decks.append((r,b,True))
    # Build all allowed variants, and pair shorter variants with one suffix or
    # prefix continuation to cover restore and cleanup under distinct context.
    motifs=guided_motifs(stages,optional,12)
    pool=set(motifs)
    for a,b in product(motifs,motifs):
        if len(a)+len(b)<=12:
            pool.add(a+b)
    for r in sorted(pool-old_routes):
        b=bits(r)
        if b:
            decks.append((r,b,False))
    picked,matched=minimal(decks,(1<<len(controls))-1,PLANS,base)
    next_deck=[encoded(r) for r in picked]
    next_deck.extend(old[:PLANS-len(next_deck)])
    assert len(next_deck)==PLANS and all(len(p["ops"])<=12 for p in next_deck)
    assert not machine.quick_judge(model,good,TRIALS,next_deck,conjuration._type_check,seed=seed)[0]
    old_bits=[machine.quick_judge(model,wrong,TRIALS,old,conjuration._type_check,seed=seed)[0]
              for wrong in controls]
    new_bits=[machine.quick_judge(model,wrong,TRIALS,next_deck,conjuration._type_check,seed=seed)[0]
              for wrong in controls]
    assert all(y or not x for x,y in zip(old_bits,new_bits)), (name,seed,old_bits,new_bits)
    return {"incumbent":old_bits,"candidate":new_bits,"minimal_traces":picked,
            "uncovered_exact_controls":[i for i in range(len(controls)) if not (matched & 1<<i)]}

if __name__=="__main__":
    out={}
    for name,card in (CASES|EXTRA).items():
        out[name]=[plan_card(name,card,s) for s in SEEDS]
        print(name, [x["candidate"] for x in out[name]],flush=True)
    (HERE/"round5-results.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")

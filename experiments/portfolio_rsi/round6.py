"""Forward check fixed round-4 algorithms on the later two portfolio reductions."""
import json
from casebook import compile_card
from exam import HERE, PLANS, SEEDS, TRIALS, machine, conjuration
from round4 import alias, linear_decks
from round5 import EXTRA

def evaluate():
    out={}
    for name,card in EXTRA.items():
        impl=compile_card(card)
        c,good=impl()
        names,pool=alias(c)
        back={v:k for k,v in names.items()}
        row={}
        for mode in ("baseline","anonymous","guided"):
            so=[]
            ordered=tuple(names[e] for e in card["prior"]) if mode=="guided" else ()
            optional=tuple(names[e] for e in card["optional"]) if mode=="guided" else ()
            for seed in SEEDS:
                deck=linear_decks(pool,PLANS,seed,ordered,optional,mode)
                assert len(deck)==PLANS and all(machine.valid_plan(pool,p) for p in deck)
                traces=[machine.as_input(dict(p,ops=[[back[k],v] for k,v in p["ops"]])) for p in deck]
                def verdict(f):
                    return machine.quick_judge(c,f,TRIALS,traces,conjuration._type_check,seed=seed)[0]
                assert not verdict(good)
                so.append([verdict(impl(i)[1]) for i in range(len(card["facts"]))])
            row[mode]=so
        out[name]=row
        print(name,row,flush=True)
    return out

if __name__=="__main__":
    (HERE/"round6-forward.json").write_text(json.dumps(evaluate(),indent=2)+"\n",encoding="utf-8")

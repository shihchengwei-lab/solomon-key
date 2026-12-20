"""Check witnesses and run new portfolio cards under the incumbent's 14x12 budget."""
import json
from pathlib import Path
from casebook import CASES, compile_card
from exam import machine, conjuration, incumbent, plans, SEEDS, TRIALS

def main():
    rows={}
    for name, card in CASES.items():
        impl=compile_card(card)
        c, correct=impl()
        inputs=[machine.as_input({"init":{},"ops":[[k,{}] for k in route]})
                for route,_,_ in card["facts"]]
        assert not machine.quick_judge(c,correct,1,inputs,conjuration._type_check,seed=0)[0],name
        archived=[]
        for k, inp in enumerate(inputs):
            assert machine.quick_judge(c,impl(k)[1],1,[inp],conjuration._type_check,seed=0)[0],(name,k)
            archived.append([machine.quick_judge(c,impl(k)[1],TRIALS,plans(incumbent,c,seed),
                                                conjuration._type_check,seed=seed)[0]
                             for seed in SEEDS])
        rows[name]={"explicit_witnesses":len(inputs),"incumbent_each_seed":archived,
                    "three_seed_hits":sum(all(x) for x in archived)}
        print(name,rows[name],flush=True)
    Path(__file__).with_name("casebook-baseline.json").write_text(json.dumps(rows,indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":
    main()

"""Score the already fixed finalist on an untouched model. This is not a promotion gate."""
import json
from pathlib import Path
from exam import load, HERE, incumbent, plans, SEEDS, machine, conjuration, TRIALS
from witnesses import exact_status

def main():
    c=load(HERE/"iceberg.py")
    finalist=load(HERE/"candidate_d.py").plan_sequences
    direct=machine.as_input({"init":{"include_counts":False},"ops":[
        ["add_file",{"footer":{"file":"p","rows":[None,7]}}],["scan",{"null_only":True}]]})
    assert exact_status(c,c.implementation(),direct)
    assert not exact_status(c,c.implementation("bounds_ignore_mixed_null"),direct)
    out={}
    for key,gen in [("incumbent",incumbent),("finalist",finalist)]:
        deck=[plans(gen,c,s) for s in SEEDS]
        out[key]={str(f):[machine.quick_judge(c,c.implementation(f),TRIALS,p,conjuration._type_check,seed=s)[0]
                           for s,p in zip(SEEDS,deck)] for f in (None,*c.FAULTS)}
        assert not any(out[key]["None"])
    Path(__file__).with_name("transfer-iceberg.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
    print({k:{f:hits for f,hits in v.items() if f!="None"} for k,v in out.items()},flush=True)
if __name__=="__main__":
    main()

"""Deterministic witness lane. Kept separate from generator rankings."""
from casebook import CASES, compile_card
from exam import machine, conjuration, load, HERE

def exact_status(model, impl, inp):
    r=machine.Reduced(model,conjuration._type_check,impl)
    out=r.call(**inp)
    return all(rule["check"](inp,out) for rule in r.RULES)

def evaluate():
    result={}
    for name, spec in CASES.items():
        make=compile_card(spec)
        model, correct=make()
        for k,(events,_,_) in enumerate(spec["facts"]):
            inp=machine.as_input({"init":{},"ops":[[e,{}] for e in events]})
            assert exact_status(model,correct,inp)
            assert not exact_status(model,make(k)[1],inp)
        result[name]=len(spec["facts"])
    h=load(HERE/"hudi.py")
    p=load(HERE/"paimon.py")
    # Source-shaped direct observations are not credited to the planner.
    hcase=machine.as_input({"init":{"global_index":False},"ops":[["merge",{"rows":[h.A,h.A]}]]})
    pcase=machine.as_input({"init":{"evolution":True},"ops":[
        ["append",{"row":{"id":1,"x":5,"y":9}}],["patch",{"field":{"id":1,"x":0}}],
        ["scan",{"delta":False}],["scan",{"delta":True}]]})
    assert exact_status(h,h.implementation(),hcase)
    assert not exact_status(h,h.implementation("null_skips_duplicate"),hcase)
    assert exact_status(p,p.implementation(),pcase)
    assert not exact_status(p,p.implementation("patch_drops_id"),pcase)
    assert not exact_status(p,p.implementation("delta_admits_evolution"),pcase)
    result["hudi"] = 1
    result["paimon"] = 2
    return result
if __name__=="__main__":
    print(evaluate())

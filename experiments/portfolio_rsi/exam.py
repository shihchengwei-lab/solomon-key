"""Solomon Vassago's fifth (experimental) examiner. No production changes."""
import copy
import importlib.util
from pathlib import Path
import sys
from functools import lru_cache
from hypothesis import strategies as st

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if not (ROOT / "goetia").exists():
    import os
    ROOT = Path(os.environ["SOLOMON_HOME"])
    HERE = ROOT / "experiments" / "portfolio_rsi"
sys.path.insert(0, str(ROOT))
from goetia import machine, conjuration
from goetia.hunters.vassago_machine_v2 import plan_sequences as incumbent

NAME = "plan_sequences"
SIGNATURE = "def plan_sequences(pool: dict, n: int, seed: int) -> list[dict]"
DESCRIPTION = "Improve sequence generation within a fixed budget. Preserve every incumbent hit and add a fault family."
TRIAL_TIMEOUT = 800
ATOM = st.one_of(st.integers(-5, 5), st.none(), st.booleans(), st.text(max_size=2))
VALUE = st.recursive(ATOM, lambda inner: st.one_of(st.lists(inner, max_size=3),
                     st.dictionaries(st.sampled_from(("x","y","z")),inner,max_size=2)), max_leaves=6)
ARGS = st.dictionaries(st.sampled_from(("x","y","z")), VALUE,max_size=2)
INPUTS = {"pool": st.builds(lambda init, cmd, m: {"init":init,"commands":cmd,"max_steps":m},
                           st.lists(ARGS,min_size=1,max_size=2),
                           st.dictionaries(st.sampled_from(("c1","c2","c3")),st.lists(ARGS,min_size=1,max_size=5),
                                           min_size=1,max_size=3),
                           st.integers(0,12)),
          "n":st.integers(0,24), "seed":st.integers(0,200)}
RULES = [{"id":"R1","text":"Return exactly n plans","check":lambda i,o:isinstance(o,list) and len(o)==i["n"]},
         {"id":"R2","text":"Plans use only supplied values and respect max_steps",
          "check":lambda i,o:all(machine.valid_plan(i["pool"], p) for p in o)}]
EXAMPLES = []
SEEDS = (0,1,2)
PLANS = 14
TRIALS = 12
BENCHMARK_TEXT = "Three seeds. 14 sequences per seed, <=12 operations each in new models. Equal random baseline. No loss on any seed."

def load(path):
    spec = importlib.util.spec_from_file_location(path.stem,path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def plans(gen, c, seed, n=PLANS):
    pool = machine.sample_pool(c)
    for p in (pool,):
        p["max_steps"] = min(p["max_steps"],12)
    names = {k:f"c{i}" for i,k in enumerate(pool["commands"],1)}
    back = {b:a for a,b in names.items()}
    anon = dict(pool,commands={names[k]: v for k,v in pool["commands"].items()})
    saved = copy.deepcopy(anon)
    out = gen(anon,n,seed)
    if anon != saved or out != gen(copy.deepcopy(saved),n,seed):
        raise ValueError("planner mutated input or is nondeterministic")
    if len(out) != n or any(not machine.valid_plan(saved,p) for p in out):
        raise ValueError("planner violated its budget or pool")
    return [machine.as_input(dict(p,ops=[[back[k],v] for k,v in p["ops"]])) for p in out]

def score(gen):
    result = {}
    for name in ("hudi","paimon"):
        model = load(HERE / f"{name}.py")
        by_seed = [plans(gen,model,s) for s in SEEDS]
        per = {}
        for fault in ("correct",*model.FAULTS):
            fs = model.implementation(None if fault=="correct" else fault)
            per[fault] = [machine.quick_judge(model,fs,TRIALS,p,conjuration._type_check,seed=s)
                          for s,p in zip(SEEDS,by_seed)]
        result[name] = per
    return result

def legacy(gen):
    # Exact plan identity on legacy pools is stronger than repeating a subset of their verdicts.
    return {name:all(plans(gen,c,s,n)==plans(incumbent,c,s,n) for s in SEEDS for n in (14,200))
            for name in ("devotion","block_cache","index_cache")
            for c in (load(ROOT/"examples"/name/"contract.py"),)}

@lru_cache(maxsize=1)
def baseline():
    return score(incumbent)

def BENCHMARK(gen):
    old, new = baseline(),score(gen)
    prior = legacy(gen)
    losses, gains, fp = [], [], []
    board = {}
    for name, rows in new.items():
        if any(hit for hit,_ in rows["correct"]):
            fp.append(name)
        for key, hits in rows.items():
            if key=="correct":
                continue
            before = [s for s,(caught,_) in enumerate(old[name][key]) if caught]
            after = [s for s,(caught,_) in enumerate(hits) if caught]
            losses.extend(f"{name}/{key}@{s}" for s in sorted(set(before)-set(after)))
            if len(after)==len(SEEDS) and len(before)<len(SEEDS):
                gains.append(f"{name}/{key}")
        board[name] = {"incumbent":sum(all(h[0] for h in v) for k,v in old[name].items() if k!="correct"),
                       "candidate":sum(all(h[0] for h in v) for k,v in rows.items() if k!="correct"),
                       "total":len(rows)-1}
    train = set(load(HERE/"hudi.py").TRAIN)
    train_gains = [g for g in gains if g.split("/")[0]=="hudi" and g.split("/")[1] in train]
    reasons = ([f"existing per-seed detections lost: {len(losses)}"] if losses else [])
    reasons += (["a correct implementation was rejected"] if fp else [])
    reasons += (["a legacy plan changed"] if not all(prior.values()) else [])
    reasons += (["no new three-seed training mechanism detected"] if not train_gains else [])
    return {"passed":not reasons,"reasons":reasons,"summary":str(board),"legacy_equal":prior,
            "board":board,"losses":losses,"gains":gains,"false_positives":fp,
            "details":new,"baseline_details":old}

if __name__=="__main__":
    import json
    bench = BENCHMARK(load(Path(sys.argv[1])).plan_sequences) if len(sys.argv)>1 else baseline()
    print(json.dumps(bench,indent=2,ensure_ascii=False))

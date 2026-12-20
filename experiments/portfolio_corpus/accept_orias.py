"""Verify the frozen experimental admission evidence, not a release action."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "orias_evidence"
MODELS = {
    "core": ("training","fresh","later"),
    "optimizer": ("optimizer-r8","optimizer-page-r9"),
}


def load(name):
    return json.loads((ROOT/(name+".json")).read_text(encoding="utf-8"))


def summary():
    all_models={}
    seeds=None
    for lane,names in MODELS.items():
        rows={}
        for name in names:
            r=load(name)
            assert r["routes"]==14 and r["max_steps"]==12
            if seeds is None:
                seeds=r["seeds"]
            assert r["seeds"]==seeds and len(set(seeds))==64
            for model,record in r["models"].items():
                # Use the final page-ranking iteration, not its previously
                # partial stage-eight result. Keep the fresh pushdown result.
                if name=="optimizer-r8" and model=="holdout_pagination":
                    continue
                assert model not in rows and not record["losses"]
                rows[model]=record["faults"]
        vals=[x for model in rows.values() for x in model.values()]
        assert all(len(x["candidate"])==len(seeds) and all(x["candidate"]) for x in vals)
        all_models[lane]={"models":len(rows),"fault_controls":len(vals),"seeds":len(seeds),
            "candidate":sum(bool(n) for x in vals for n in x["candidate"]),
            "r3":sum(bool(n) for x in vals for n in x["r3"]),
            "v2":sum(bool(n) for x in vals for n in x["v2"])}
    return all_models


if __name__=="__main__":
    print(json.dumps(summary(),indent=2))

"""Check the experimental planner's own contract using the engine's plan validator."""
from copy import deepcopy
from pathlib import Path

from hypothesis import given, settings, strategies as st

from reuse import ROOT
from exam import incumbent, load, machine
from semantic import overlay, planned

LABELS = ("c1","c2","c3","c4")
ARGS = st.fixed_dictionaries({"lane":st.integers(0,3)})
POOL = st.builds(lambda starts,options,limit: {"init":starts,"commands":options,"max_steps":limit},
    st.lists(ARGS,min_size=1,max_size=3,unique_by=repr),
    st.dictionaries(st.sampled_from(LABELS),st.lists(ARGS,min_size=1,max_size=3,unique_by=repr),
                    min_size=1),
    st.integers(0,12))


@settings(max_examples=160,derandomize=True,deadline=None,database=None)
@given(POOL, st.integers(0,24), st.integers(0,100))
def plan_contract(pool,n,seed):
    snapshot=deepcopy(pool)
    base=incumbent(pool,n,seed)
    assert planned(pool,n,seed,None)==base
    cmds=pool["commands"]
    # The planner must either place the proposed route intact or leave it out:
    # shortening a public logical contrast would make it a different test.
    hint={"init":pool["init"][0],"ops":[[op,opts[0]] for op,opts in cmds.items()]}
    roles=tuple(cmds)[:3] if len(cmds)>=3 else None
    a=planned(pool,n,seed,roles,contrasts=[hint])
    b=planned(deepcopy(pool),n,seed,roles,contrasts=[deepcopy(hint)])
    assert a==b and pool==snapshot and len(a)==n
    assert all(machine.valid_plan(pool,seq) for seq in a)
    if len(hint["ops"])>pool["max_steps"]:
        assert a==planned(pool,n,seed,roles)


def legacy():
    for name in ("devotion","block_cache","index_cache"):
        m=load(ROOT/"examples"/name/"contract.py")
        pool=machine.sample_pool(m)
        for seed in (0,1,17,43):
            for n in (0,4,14,200):
                assert planned(pool,n,seed,None)==incumbent(pool,n,seed), (name,seed,n)
    pool={"init":[{}],"commands":{"read":[{}]},"max_steps":3}
    try:
        overlay(pool,4,0,incumbent(pool,4,0),[{"init":{},"ops":[["invented",{}]]}])
    except ValueError:
        pass
    else:
        raise AssertionError("out-of-pool operation accepted")


if __name__=="__main__":
    plan_contract()
    legacy()
    print("160 generated planner-contract cases and 48 exact legacy deck comparisons passed.")

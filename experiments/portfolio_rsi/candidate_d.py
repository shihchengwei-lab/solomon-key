"""Choose short contrasts for nested batches; keep the map-value probe behavior."""
from experiments.portfolio_rsi import candidate_b, candidate_c

def plan_sequences(pool, n, seed):
    values=(v for choices in pool["commands"].values() for args in choices for v in args.values())
    if any(isinstance(v,list) and any(isinstance(row,list) for row in v) for v in values):
        return candidate_c.plan_sequences(pool,n,seed)
    return candidate_b.plan_sequences(pool,n,seed)

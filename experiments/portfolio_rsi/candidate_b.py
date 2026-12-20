"""Structured-value probes with two low-diversity incumbent slots reallocated."""
from experiments.portfolio_rsi.probe import improve
def plan_sequences(pool, n, seed):
    return improve(pool,n,seed,reserve=2)

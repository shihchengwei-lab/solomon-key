"""Orias R6: preserve both execution paths in the same ordinary trace."""
from itertools import product

from semantic import rotate, row, spread


def index_paths(pool, values, encode, seed):
    """Compare direct and built paths on the same data, then vary a write."""
    ops = pool["commands"]
    lookups = {x["key"]:x for x in ops["lookup"]}
    pair = []
    mutations = []
    fixed = []
    modes = {bool(x["short"]):x for x in ops["set_format"]}
    for initial,build,fmt in product(pool["init"],ops["build"],ops["set_format"]):
        mode = bool(fmt["short"])
        if initial["populated"]:
            for value in values:
                before, after = encode(value,False),encode(value,mode)
                if after not in lookups:
                    continue
                query = ("lookup",lookups[after])
                trace = row(initial,("set_format",fmt),query,("build",build),query)
                (pair if before!=after else fixed).append(trace)
        # A write must be visible in the canonical and alternate views.
        # Build in canonical mode; check both views after applying the same write.
        if not mode and True in modes:
            for change in ops["append"]:
                canonical = encode(change["value"],False)
                alternate = encode(change["value"],True)
                if canonical in lookups and alternate in lookups:
                    q = ("lookup",lookups[canonical])
                    mutations.append(row(initial,("set_format",fmt),("build",build),q,
                                         ("append",change),q,("set_format",modes[True]),
                                         ("lookup",lookups[alternate])))
    # One paired path and one post-build change always precede extra controls.
    bands = [rotate(group,seed) for group in (pair,mutations,fixed)]
    return [data[i] for i in range(max(map(len,bands),default=0))
            for data in bands if i<len(data)]


def toggled_paths(pool, workflow, mode_key, seed):
    """Hold the setup and query constant across an explicitly declared toggle."""
    prepare,mode,observe=workflow
    ops=pool["commands"]
    quiet=[x for x in ops[mode] if x.get(mode_key) is False]
    active=[x for x in ops[mode] if x.get(mode_key) is True]
    out=[]
    for initial,setup,left,right,q in product(pool["init"],ops[prepare],quiet,active,ops[observe]):
        route=row(initial,(prepare,setup),(mode,left),(observe,q),(mode,right),(observe,q))
        # First cover distinct starter fixtures or query shapes; do not score
        # whether the two operations happen to agree.
        group=repr((initial,q))
        out.append((group,route))
    return spread(out,seed)

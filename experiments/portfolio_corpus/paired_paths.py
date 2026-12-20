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
        for change in ops["append"]:
            after = encode(change["value"],mode)
            if after in lookups:
                query = ("lookup",lookups[after])
                mutations.append(row(initial,("set_format",fmt),("build",build),query,
                                     ("append",change),query))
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

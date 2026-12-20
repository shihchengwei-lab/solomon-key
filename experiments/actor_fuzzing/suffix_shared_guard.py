"""Guard explicitly visible shared-field checks while swapping blind suffixes."""
import json

from . import causal_suffix, suffix_dominance


def shared_values(task):
    local = tuple(task.get("resource_observations", {}).values())
    if not local:
        return {}
    residual = {}
    for state, observation in task["model"]["observe"].items():
        try:
            value = json.loads(observation)
            if not isinstance(value, list):
                return {}
            rest = list(value)
            for projection in local:
                rest.remove(json.loads(projection[state]))
            if not rest:
                return {}
        except (ValueError, TypeError):
            return {}
        residual[state] = json.dumps(rest, sort_keys=True)
    return residual


def select(task, prefixes, pools):
    model = task["model"]
    edges, initial = model["edges"], model["start"]
    fields = shared_values(task)
    prepared = []
    protections = []
    for prefix, options in zip(prefixes, pools):
        state, possible = causal_suffix.unresolved(task, prefix)
        observed = {s:suffix_dominance.exposed(task,state,possible,s) for s in options}
        original = options[0]
        def guards(word, start):
            checks=set()
            for event in word:
                nxt=edges[start][event]
                if fields and (fields[nxt] != fields[start] or fields[start] != fields[initial]):
                    # Preserve which concrete operation checks update/stability
                    # of a shared observable (not which fault variant).
                    checks.add((start,event))
                start=nxt
            return checks
        protections.append(guards(prefix,initial))
        supports={s:guards(s,state) for s in options}
        safe=[s for s in options if observed[s]>observed[original]]
        ranked=causal_suffix.rank_options(task,prefix,safe)
        prepared.append((original,supports,ranked))
    core=set().union(*protections)
    required=core.union(*(opts[original] for original,opts,_ in prepared))
    deck=[original for original,_,_ in prepared]
    for i,(original,options,ranked) in enumerate(prepared):
        other=core.union(*(prepared[j][1][word] for j,word in enumerate(deck) if i!=j))
        for word in ranked:
            if required <= (other | options[word]):
                deck[i]=word
                break
    return deck

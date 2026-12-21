"""A sequence generator that looks at what happened before choosing what to try next.

The default generator must hand over all its sequences at once, without seeing the
implementation or any result. This one is given the same material and the same number
of sequences, plus one thing: after each sequence it sees what the judge already
records, the query results after every step. It keeps a sequence when it showed
something not seen before and builds the next one from the kept ones.

Nothing here names a contract, a command, a fault, or a number of steps to wait.
The moves are generic: continue a kept sequence, repeat one operation (alone, or
followed by something else), alternate two operations, join two kept sequences,
change one argument. Kept sequences that showed more, and have been built on less,
are chosen more often.
"""
import random


def _shape(value, depth=0):
    """Coarse description of a value: equal shapes are treated as nothing new."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, int):
        return ("int", value) if -2 <= value <= 16 else ("big", (value > 0) - (value < 0), value.bit_length())
    if isinstance(value, float):
        return ("float", (value > 0) - (value < 0))
    if isinstance(value, str):
        return ("str", value) if len(value) <= 12 else ("text", len(value).bit_length())
    if isinstance(value, (list, tuple)):
        inner = tuple(sorted({repr(_shape(x, depth + 1)) for x in value[:8]})) if depth < 2 else ()
        return ("seq", min(len(value), 4), inner)
    if isinstance(value, dict):
        inner = tuple(sorted((str(k), repr(_shape(v, depth + 1))) for k, v in list(value.items())[:8])) if depth < 2 else ()
        return ("map", min(len(value), 4), inner)
    return type(value).__name__


def signs(trace):
    """Everything a trace showed: outcomes, which observations moved, and what followed what."""
    seen = set()
    before, previous = trace["start"], None
    for query, value in before.items():
        seen.add(("state", query, repr(_shape(value))))
    for step in trace["steps"]:
        after = step["after"]
        outcome = step["error"] or repr(_shape(step["result"]))
        moved = (step["op"], outcome if step["error"] else "ok", tuple(q for q in after if after[q] != before.get(q)))
        seen.add(("outcome", step["op"], outcome))
        seen.add(("moved",) + moved)
        if previous is not None:
            seen.add(("then", previous, moved))
        for query, value in after.items():
            seen.add(("state", query, repr(_shape(value))))
        before, previous = after, moved
    return seen


def explore(pool, run, budget, seed):
    """Run at most `budget` sequences through run(sequence) and return them in order.

    run returns the trace, or raises when the implementation breaks the basic protocol.
    Every value comes unchanged from pool, and no sequence exceeds pool["max_steps"].
    """
    rng = random.Random(seed)
    limit = pool["max_steps"]
    names = sorted(pool["commands"])
    tried, kept, known = [], [], set()

    def op():
        name = rng.choice(names)
        return [name, rng.choice(pool["commands"][name])]

    def attempt(init, ops):
        sequence = {"init": init, "ops": [list(o) for o in ops[:limit]]}
        tried.append(sequence)
        try:
            new = signs(run(sequence)) - known
        except Exception:
            new = {("broke", len(tried))}   # a protocol failure is always worth building on
        if new:
            known.update(new)
            kept.append({"seq": sequence, "uses": 0, "gain": len(new)})

    if budget > 0:
        attempt(rng.choice(pool["init"]), [])
    if limit == 0 or not names:
        while len(tried) < budget:
            attempt(rng.choice(pool["init"]), [])
        return tried

    while len(tried) < budget:
        # favour sequences that showed more and have been built on less
        parent = rng.choices(kept, weights=[k["gain"] / (1 + k["uses"]) for k in kept])[0]
        parent["uses"] += 1
        init, ops = parent["seq"]["init"], [list(o) for o in parent["seq"]["ops"]]
        if len(ops) >= limit:
            ops = ops[:rng.randrange(limit)]
        room = limit - len(ops)
        move = rng.randrange(6)
        if move == 0:      # continue with a few fresh operations
            ops += [op() for _ in range(rng.randint(1, min(4, room)))]
        elif move == 1:    # repeat one operation, for as long as the draw says
            again = ops[-1] if ops and rng.random() < 0.5 else op()
            ops += [list(again) for _ in range(rng.randint(1, room))]
        elif move == 2:    # repeat one operation, then do something else
            again = op()
            count = rng.randint(1, room)
            ops += [list(again) for _ in range(count)] + [op() for _ in range(min(2, room - count))]
        elif move == 3:    # alternate two operations
            a, b = op(), op()
            ops += [list(x) for _ in range(rng.randint(1, max(1, room // 2))) for x in (a, b)]
        elif move == 4:    # join with the tail of another kept sequence
            other = rng.choice(kept)["seq"]["ops"]
            ops += [list(o) for o in other[rng.randrange(len(other) + 1):]]
        elif ops:          # change one argument
            i = rng.randrange(len(ops))
            ops[i] = [ops[i][0], rng.choice(pool["commands"][ops[i][0]])]
        if rng.random() < 0.1:
            init = rng.choice(pool["init"])
        attempt(init, ops)
    return tried

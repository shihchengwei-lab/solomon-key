"""Two ordinary bounded business workflows, with separate scoring variants."""


def loan(state, event):
    phase, queued = state
    if event == "B" and phase == 0:
        return 1, queued
    if event == "Q" and phase in (1, 2):
        return phase, True
    if event == "P" and phase == 1:
        return 2, queued
    if event == "C" and phase == 1:
        return (1 if queued else 0), False
    if event == "R" and phase == 2:
        return (1 if queued else 0), False
    return state


def batch(state, event):
    stock, draft, active = state
    if event == "B" and not active:
        return stock, 0, True
    if event == "+" and active and draft < 2:
        return stock, draft + 1, True
    if event == "-" and active and draft > -2:
        return stock, draft - 1, True
    if event == "X" and active:
        return stock, 0, False
    if event == "K" and active and 0 <= stock + draft <= 3:
        return stock + draft, 0, False
    return state


CONTRACTS = (
    ("equipment-loan", (0, False), ".BQPCR", loan),
    ("inventory-batch", (1, 0, False), ".B+-XK", batch),
)


def fault_panel():
    def variants(ref, faults):
        def bind(predicate, substitute):
            def run(state, event):
                return substitute(state) if predicate(state, event) else ref(state, event)
            return run
        return {name: bind(predicate, substitute) for name, predicate, substitute in faults}
    return {
        "equipment-loan": variants(loan, (
            ("lost-waiter-on-return", lambda s, e: s == (2, True) and e == "R", lambda s: (0, False)),
            ("lost-waiter-on-cancel", lambda s, e: s == (1, True) and e == "C", lambda s: (0, False)),
            ("cancel-after-pickup", lambda s, e: s == (2, True) and e == "C", lambda s: (1, False)),
            ("drop-waiter-on-pickup", lambda s, e: s == (1, True) and e == "P", lambda s: (2, False)),
            ("duplicate-request-clears-waiter", lambda s, e: s == (2, True) and e == "Q", lambda s: (2, False)),
            ("return-before-pickup-promotes", lambda s, e: s == (1, True) and e == "R", lambda s: (1, False)),
        )),
        "inventory-batch": variants(batch, (
            ("reject-exact-capacity", lambda s, e: s[2] and s[0]+s[1] == 3 and e == "K", lambda s: s),
            ("reject-exact-zero", lambda s, e: s[2] and s[0]+s[1] == 0 and e == "K", lambda s: s),
            ("cancel-positive-commits", lambda s, e: s == (1, 2, True) and e == "X", lambda s: (3, 0, False)),
            ("duplicate-begin-drops-negative", lambda s, e: s[2] and s[1] == -2 and e == "B", lambda s: (s[0], 0, True)),
            ("overflow-closes-draft", lambda s, e: s[2] and s[0]+s[1] > 3 and e == "K", lambda s: (s[0], 0, False)),
            ("underflow-closes-draft", lambda s, e: s[2] and s[0]+s[1] < 0 and e == "K", lambda s: (s[0], 0, False)),
        )),
    }

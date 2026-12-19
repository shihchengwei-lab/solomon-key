"""New correctness variants; only used after the generator has been selected."""
from einherjar.transfer_fixtures import loan, batch


def confirmation_faults():
    def wrong(step, rule):
        def apply(state, event):
            return rule(state, event, step(state, event))
        return apply

    return {
        "equipment-loan": {
            "idle-queue-creates-reservation": wrong(loan, lambda s, e, n: (1, False) if s == (0, False) and e == "Q" else n),
            "renew-after-queue-drops-waiter": wrong(loan, lambda s, e, n: (2, False) if s == (2, True) and e == "B" else n),
            "duplicate-pickup-drops-waiter": wrong(loan, lambda s, e, n: (2, False) if s == (2, True) and e == "P" else n),
            "neither-picked-up-nor-cancelled": wrong(loan, lambda s, e, n: s if s == (1, False) and e == "C" else n),
        },
        "inventory-batch": {
            "second-negative-adjustment-ignored": wrong(batch, lambda s, e, n: s if s == (2, -1, True) and e == "-" else n),
            "valid-capacity-cut-drops-item": wrong(batch, lambda s, e, n: (0, 0, False) if s == (3, -2, True) and e == "K" else n),
            "closed-batch-adjustment-applied": wrong(batch, lambda s, e, n: (1, 0, False) if s == (0, 0, False) and e == "+" else n),
            "cancel-at-capacity-forgets-stock": wrong(batch, lambda s, e, n: (2, 0, False) if s == (3, 0, True) and e == "X" else n),
        },
    }

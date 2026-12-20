"""Second gate: prove that a silent, uncompleted retry cannot satisfy the contract."""
from types import SimpleNamespace

from cases import TEMPORAL, WITNESSES, rule, temporal
from run import exact_status


def observes_pending_retry(_init, _initial, steps):
    pending = False
    for step in steps:
        if step["op"] == "interrupt":
            pending = True
        if step["op"] == "resume":
            if (step["result"] is not None) != pending:
                return False
            pending = False
    return True


def verify():
    stronger = SimpleNamespace(**vars(TEMPORAL))
    stronger.RULES = [*TEMPORAL.RULES, rule("pending_retry_is_completed", observes_pending_retry,
                                          scope="trace")]
    sample = WITNESSES["temporal"]["position_without_identity"]
    good = temporal()
    silent = {**good, "resume": lambda state: (dict(state, saved=None), None)}
    correct_and_empty = {"init": sample["init"], "ops": sample["ops"] + [("resume", {})]}
    assert exact_status(stronger, good, correct_and_empty)
    assert not exact_status(stronger, temporal("position_without_identity"), sample)
    assert exact_status(TEMPORAL, silent, sample)
    assert not exact_status(stronger, silent, sample)
    return {"before_accepts_silent_drop": True, "after_rejects_silent_drop": True,
            "still_rejects_positional_resume": True, "correct_and_empty_resume_pass": True}


if __name__ == "__main__":
    import json
    print(json.dumps(verify(), indent=2))

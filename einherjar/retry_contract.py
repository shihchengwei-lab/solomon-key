"""Pure event-sequence contract for a simulated work item."""
from dataclasses import dataclass, replace

TOKENS = ".SFKXntbea"
TRAINING = (
    "late_retry", "premature_retry", "flat_backoff", "finish_waiting",
    "duplicate_fail_slips_due", "forget_retry_cap",
)


@dataclass(frozen=True)
class Spec:
    base_delay: int
    max_attempts: int


@dataclass(frozen=True)
class State:
    phase: str = "idle"
    clock: int = 0
    attempt: int = 0
    due: int | None = None


def step(spec, state, event, amount=0, fault=""):
    if event == "T":
        now = state.clock + amount
        updated = replace(state, clock=now)
        if state.due is None:
            return updated
        eligible = now >= state.due
        if fault == "late_retry" or fault == "late_after_second" and state.attempt >= 2:
            eligible = now > state.due
        if fault == "premature_retry" or fault == "early_after_second" and state.attempt >= 2:
            eligible = now + 1 >= state.due
        if state.phase == "waiting" and eligible:
            count = state.attempt + (2 if fault == "double_attempt_after_second" and state.attempt >= 2 else 1)
            return State("running", now, count)
        if fault == "stale_cancel_wakeup" and state.phase == "cancelled" and eligible:
            return State("running", now, state.attempt + 1)
        return updated
    if event == "S":
        if state.phase == "idle" or fault == "restart_after_cancel" and state.phase == "cancelled":
            return State("running", state.clock, 1)
    elif event == "F":
        if state.phase == "running":
            cap = spec.max_attempts
            if fault == "forget_retry_cap":
                cap += 1
            if fault == "short_retry_cap" and cap >= 3:
                cap -= 1
            if state.attempt >= cap:
                return State("failed", state.clock, state.attempt)
            delay = spec.base_delay * (1 if fault == "flat_backoff" else 2 ** (state.attempt - 1))
            return State("waiting", state.clock, state.attempt, state.clock + delay)
        if fault == "duplicate_fail_slips_due" and state.phase == "waiting":
            return replace(state, due=state.due + 1)
    elif event == "K" and (state.phase == "running" or fault == "finish_waiting" and state.phase == "waiting"):
        return State("finished", state.clock, state.attempt)
    elif event == "X":
        if state.phase in ("running", "waiting"):
            if fault == "stale_cancel_wakeup" and state.phase == "waiting":
                return replace(state, phase="cancelled")
            return State("cancelled", state.clock, state.attempt)
        if fault == "double_cancel_resets" and state.phase == "cancelled":
            return State(clock=state.clock)
    return state


def realize(token, state):
    """Compile a test recipe into a normal event using only the reference spec."""
    if token in "SFKX.":
        return token, 0
    if token == "n":
        return "T", 0
    if token == "t":
        return "T", 1
    remaining = 1 if state.due is None else max(0, state.due - state.clock)
    offset = {"b": -1, "e": 0, "a": 1}[token]
    return "T", max(0, remaining + offset)


def observe(state):
    # The worker API exposes status and attempt count, not its internal timer.
    return state.phase, state.attempt

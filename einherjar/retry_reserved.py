"""Public reserved cases, loaded after the rehearsal champion is frozen."""
from einherjar.retry_contract import Spec

RESERVED_SPECS = (Spec(3, 3), Spec(5, 4))
RESERVED_FAULTS = (
    "late_after_second", "early_after_second", "double_attempt_after_second",
    "stale_cancel_wakeup", "restart_after_cancel", "short_retry_cap", "double_cancel_resets",
)

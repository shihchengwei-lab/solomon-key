"""File-based verification: one CLI adapter for ordinary and deep checks."""
from pathlib import Path

from . import contract, deep_trial as deep_mod, machine, orobas, verification


def judge_file(contract_path, candidate_path, trials, *, deep=None):
    """Judge an existing Python candidate without changing the normal replay store."""
    if deep is not None:
        deep_mod.bounds(deep["max_steps"], deep["extra_ops"])
    if trials < 1:
        raise ValueError("--trials must be positive")
    try:
        sealed = contract.open_sealed(contract_path)
    except contract.NotSealed as problem:
        return _report(None, orobas.outcome([str(problem)], [], None))
    mod = sealed.module
    if deep is not None:
        if not machine.is_machine(mod) or not hasattr(mod, "DEEP_MODEL"):
            raise ValueError("use a sealed Python machine contract with a DEEP_MODEL declaration")
        if deep["max_steps"] <= machine.max_steps(mod):
            raise ValueError("deep --max-steps must exceed the contract's normal MAX_STEPS")
    candidate_path = Path(candidate_path)
    if candidate_path.suffix.lower() != ".py":
        prefix = "deep trial" if deep is not None else "judge"
        raise ValueError(f"{prefix} requires an existing Python candidate (.py)")
    code = candidate_path.read_text(encoding="utf-8")
    result = verification.evaluate(sealed, code, trials,
                                   replay_file=sealed.path.with_name("counterexamples.json"), deep=deep)
    return _report(result.trial, result.outcome)


def _report(trial, outcome):
    return {"trial": trial, "verdict": outcome.as_dict(), "baseline_passed": outcome.baseline_passed,
            "exit_code": outcome.exit_code}

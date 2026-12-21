"""File-based verification: one CLI adapter for ordinary and deep checks."""
from pathlib import Path

from . import andromalius, contract, deep_trial as deep_mod, machine, orobas, verification


def judge_file(contract_path, candidate_path, trials, *, deep=None):
    """Judge an existing Python candidate without changing the normal replay store."""
    if deep is not None:
        deep_mod.bounds(deep["max_steps"], deep["extra_ops"])
    if trials < 1:
        raise ValueError("--trials must be positive")
    contract_path = Path(contract_path).resolve()
    seal_p = andromalius.check_seal(contract_path)
    if seal_p:
        return {"trial": None, "verdict": orobas.judge(seal_p, [], None), "exit_code": 1}
    mod = contract.load(contract_path)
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
    result = verification.evaluate(contract_path, mod, code, trials,
                                   replay_file=contract_path.with_name("counterexamples.json"),
                                   deep=deep)
    trial, verdict = result.trial, result.verdict
    status = ((trial or {}).get("deep") or {}).get("status")
    baseline_passed = verdict["passed"] if status != "failed" else True
    if deep is not None and verdict["passed"] and status != "passed":
        verdict = {"passed": False, "reasons": [f"Deep trial did not complete: {status or 'missing report'}"]}
        exit_code = 2
    else:
        exit_code = 0 if verdict["passed"] else 1
    return {"trial": trial, "verdict": verdict, "baseline_passed": baseline_passed, "exit_code": exit_code}

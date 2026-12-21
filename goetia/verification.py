"""One evaluator for sealed candidates. Callers own reports and witness persistence."""
from dataclasses import dataclass
from pathlib import Path
import shutil
import tempfile

from . import andromalius, contract, machine, malphas, orobas, vassago


@dataclass(frozen=True)
class Evaluation:
    seal_problems: list[str]
    scan_problems: list[str]
    trial: dict | None
    verdict: dict
    wasm: bytes | None = None


def _python_candidate(mod, code):
    if machine.is_framed(mod):
        scan = andromalius.scan_machine(code, machine.hook_names(mod)) + andromalius.scan_pure(code)
        return scan, machine.compose(mod, code)
    if machine.is_machine(mod):
        return andromalius.scan_machine(code, machine.function_names(mod)), code
    return andromalius.scan_code(code, mod.NAME), code


def evaluate(contract_path, mod, code, trials, *, lang="python", replay_file=None, deep=None):
    """Run the existing sealed check without writing candidate or replay artifacts."""
    if lang not in ("python", "rust"):
        raise ValueError(f"unknown candidate language: {lang}")
    seal_p = andromalius.check_seal(contract_path)
    if lang == "rust":
        scan_p, prepared_code = andromalius.scan_rust(code), code
    else:
        scan_p, prepared_code = _python_candidate(mod, code)
    trial = None
    wasm = None
    if not seal_p and not scan_p:
        with tempfile.TemporaryDirectory(prefix="vassago-") as tmp:
            work = Path(tmp)
            if lang == "rust":
                built = malphas.build(prepared_code, work / "candidate.wasm")
                if not built["ok"]:
                    trial = {"loaded": False, "load_error": "Build failed: " + " / ".join(built["errors"][:6]),
                             "examples": [], "rules": []}
                else:
                    scan_p = andromalius.check_build(built)
                    if not scan_p:
                        candidate = Path(built["wasm"])
                        wasm = candidate.read_bytes()
            else:
                candidate = work / "candidate.py"
                candidate.write_text(prepared_code, encoding="utf-8")
            if trial is None and not scan_p:
                snapshot = work / "sealed_contract.py"
                shutil.copyfile(contract_path, snapshot)
                if contract.fingerprint(snapshot) != contract.read_seal(contract_path)["sha256"]:
                    seal_p = ["The contract copy does not match its seal"]
                else:
                    options = {"deep": deep} if deep is not None else {}
                    trial = vassago.trial(snapshot, candidate, trials,
                                          timeout=getattr(mod, "TRIAL_TIMEOUT", 120),
                                          replay_file=replay_file, **options)
        seal_p = seal_p or andromalius.check_seal(contract_path)
    return Evaluation(seal_p, scan_p, trial, orobas.judge(seal_p, scan_p, trial), wasm)

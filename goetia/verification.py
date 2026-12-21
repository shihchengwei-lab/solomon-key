"""One evaluator for sealed contracts. Callers own reports and witness persistence."""
from dataclasses import dataclass
from pathlib import Path
import tempfile

from . import andromalius, machine, malphas, orobas, vassago


@dataclass(frozen=True)
class Evaluation:
    seal_problems: list[str]
    scan_problems: list[str]
    trial: dict | None
    outcome: orobas.Outcome
    wasm: bytes | None = None

    @property
    def verdict(self):
        return self.outcome.as_dict()


def _python_candidate(mod, code):
    if machine.is_framed(mod):
        scan = andromalius.scan_machine(code, machine.hook_names(mod)) + andromalius.scan_pure(code)
        return scan, machine.compose(mod, code)
    if machine.is_machine(mod):
        return andromalius.scan_machine(code, machine.function_names(mod)), code
    return andromalius.scan_code(code, mod.NAME), code


def evaluate(sealed, code, trials, *, lang="python", replay_file=None, deep=None):
    """Judge code against the sealed bytes without writing candidate or replay artifacts.

    sealed is a contract.Sealed, so an unsealed or edited contract cannot reach this point.
    Passing deep makes an incomplete deep trial inconclusive instead of a pass.
    """
    if lang not in ("python", "rust"):
        raise ValueError(f"unknown candidate language: {lang}")
    mod, seal_p = sealed.module, []
    if lang == "rust":
        scan_p, prepared_code = andromalius.scan_rust(code), code
    else:
        scan_p, prepared_code = _python_candidate(mod, code)
    trial = None
    wasm = None
    if not scan_p:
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
                snapshot.write_bytes(sealed.source)
                options = {"deep": deep} if deep is not None else {}
                trial = vassago.trial(snapshot, candidate, trials,
                                      timeout=getattr(mod, "TRIAL_TIMEOUT", 120),
                                      replay_file=replay_file, **options)
        # The candidate ran against a copy; reject it if the contract on disk changed meanwhile.
        seal_p = andromalius.check_seal(sealed.path)
    return Evaluation(seal_p, scan_p, trial, orobas.outcome(seal_p, scan_p, trial, deep is not None), wasm)

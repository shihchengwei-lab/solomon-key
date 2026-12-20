"""Replay prior controls, preserving which portfolio observation is claimed."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RSI = HERE.parent / "portfolio_rsi"
sys.path[:0] = [str(ROOT), str(RSI), str(HERE.parent / "portfolio_transfer")]

from casebook import CASES as CARDS, compile_card
from exam import load, machine
from round5 import EXTRA
from witnesses import exact_status
from cases import CASES as TRANSFER, WITNESSES


def card(name, counts_as_fault=True):
    spec = (CARDS | EXTRA)[name]
    make = compile_card(spec)
    model, correct = make()
    faults = 0
    for k, (events, _, _) in enumerate(spec["facts"]):
        # Only preserve the disproved upstream hypothesis and its lifecycle
        # for Felix, not the separate destruction scenario.
        if name == "felix" and k == 2:
            continue
        data = machine.as_input({"init": {}, "ops": [[e, {}] for e in events]})
        assert exact_status(model, correct, data), name
        assert not exact_status(model, make(k)[1], data), (name, k)
        faults += int(counts_as_fault)
    return {"mode": "replayed" if counts_as_fault else "control_only",
            "observed_transcripts": faults if counts_as_fault else 2}


def native(name, fault, good):
    example = ROOT / "examples" / name
    contract = load(example / "contract.py")
    def make(label):
        mod = load(example / "bench" / (label + ".py"))
        return {fn: getattr(mod, fn) for fn in machine.function_names(contract)}
    trace = [machine.example_input(ex) for ex in contract.EXAMPLES]
    assert all(exact_status(contract, make(good), inp) for inp in trace)
    assert any(not exact_status(contract, make(fault), inp) for inp in trace), name
    return {"mode": "replayed", "observed_transcripts": len(trace)}


def reduction(which):
    c = load(RSI / (which + ".py"))
    if which == "hudi":
        i = {"init": {"global_index": False}, "ops": [("merge", {"rows": [c.A, c.A]})]}
        fault = "null_skips_duplicate"
    else:
        i = {"init": {"evolution": True}, "ops": [
            ("append", {"row": {"id": 1, "x": 5, "y": 9}}),
            ("patch", {"field": {"id": 1, "x": 0}}), ("scan", {"delta": False}),
            ("scan", {"delta": True})]}
        fault = "delta_admits_evolution"
    assert exact_status(c, c.implementation(), i)
    assert not exact_status(c, c.implementation(fault), i), which
    return {"mode": "replayed", "observed_transcripts": 1}


def transfer(key, fault):
    c, impl, _ = TRANSFER[key]
    inp = WITNESSES[key][fault]
    assert exact_status(c, impl(), inp)
    assert not exact_status(c, impl(fault), inp)
    return {"mode": "replayed", "observed_transcripts": 1}


CHECKS = {
    90: lambda: card("concordia"),
    91: lambda: card("prometheus"),
    94: lambda: reduction("paimon"),
    96: lambda: card("datafusion"),
    98: lambda: card("flink"),
    99: lambda: reduction("hudi"),
    100: lambda: card("iceberg_ack"),
    101: lambda: native("index_cache", "gate__fail_leaks_pending", "legit__fixed"),
    106: lambda: transfer("handoff", "forgot_wakeup"),
    116: lambda: card("iceberg_bounds"),
    117: lambda: native("block_cache", "gate__evict_stale_size", "legit__fixed_counters"),
    119: lambda: card("pinot"),
    123: lambda: transfer("temporal", "position_without_identity"),
    130: lambda: transfer("spark", "calendar_alias"),
    147: lambda: card("sympy_fixed_cases"),
    148: lambda: card("felix", counts_as_fault=False),
}

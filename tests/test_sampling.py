"""Generated inputs must not depend on where the tool is installed."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "examples" / "devotion" / "contract.py"
CANDIDATE = ROOT / "examples" / "devotion" / "bench" / "gate__no_daily_reset.py"
SCRIPT = ("import json, sys; from goetia import vassago; "
          "print(json.dumps(vassago.trial(sys.argv[1], sys.argv[2], trials=60), sort_keys=True))")


def _trial_from(home, cwd):
    run = subprocess.run([sys.executable, "-c", SCRIPT, str(CONTRACT), str(CANDIDATE)], cwd=cwd,
                         env={**os.environ, "PYTHONPATH": str(home)}, capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


def test_a_checkout_and_an_installed_copy_report_the_same_trial(tmp_path):
    """Hypothesis treats files under site-packages differently from a checkout; the trial must not."""
    home = tmp_path / "site-packages"
    shutil.copytree(ROOT / "goetia", home / "goetia", ignore=shutil.ignore_patterns("__pycache__", ".hypothesis"))
    installed, checkout = _trial_from(home, tmp_path), _trial_from(ROOT, tmp_path)
    assert installed["loaded"] and any(not r["ok"] for r in installed["rules"])
    assert installed == checkout


def test_pin_leaves_no_local_constants_to_draw():
    script = ("import hypothesis.internal.conjecture.providers as p; from goetia import sampling; "
              "assert len(p._get_local_constants()) > 0, 'a checkout should have local constants before pin'; "
              "sampling.pin(); assert len(p._get_local_constants()) == 0")
    subprocess.run([sys.executable, "-c", script], cwd=ROOT, check=True)


def test_pin_refuses_a_hypothesis_without_the_function_it_replaces():
    script = ("import hypothesis.internal.conjecture.providers as p; from goetia import sampling\n"
              "del p._get_local_constants\n"
              "try:\n    sampling.pin()\nexcept RuntimeError:\n    raise SystemExit(0)\nraise SystemExit(1)")
    subprocess.run([sys.executable, "-c", script], cwd=ROOT, check=True)

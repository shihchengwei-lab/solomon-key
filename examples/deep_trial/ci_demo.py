"""Exercise the installed CLI on the nursery contract. Requires no AI or MCP."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess


def run_demo(work):
    fixture = Path(__file__).resolve().parent
    work = work.resolve()
    work.mkdir(parents=True)
    shutil.copyfile(fixture / "contract.py", work / "contract.py")
    good = (fixture / "answer_1.py").read_text(encoding="utf-8")
    limit = 'state["donated"] >= 4'
    if good.count(limit) != 1:
        raise RuntimeError("The reference candidate no longer has the expected four-donation limit.")
    (work / "fixed.py").write_text(good, encoding="utf-8")
    (work / "wrong.py").write_text(good.replace(limit, 'state["donated"] >= 5'), encoding="utf-8")

    cli = shutil.which("solomon")
    if cli is None:
        raise RuntimeError("Install Solomon's Key and put its console command on PATH.")
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)

    def run(*args):
        return subprocess.run([cli, *args], cwd=work, env=env, timeout=60,
                              capture_output=True, text=True, encoding="utf-8")

    def require(ok, detail):
        if not ok:
            raise RuntimeError(detail)

    def judge(label, expected_exit, candidate, *extra):
        result = run("judge", "contract.py", candidate, "--trials", "12", "--json", *extra)
        (work / f"{label}.json").write_text(result.stdout, encoding="utf-8")
        require(result.returncode == expected_exit,
                f"{label}: expected exit {expected_exit}, got {result.returncode}\n"
                f"{result.stdout}\n{result.stderr}")
        report = json.loads(result.stdout)
        require(report["exit_code"] == expected_exit, f"{label}: CLI and JSON exit codes disagree")
        return report

    sealed = run("seal", "contract.py", "--yes")
    require(sealed.returncode == 0, f"Could not seal the sample: {sealed.stdout}\n{sealed.stderr}")

    ordinary = judge("ordinary", 0, "wrong.py")
    require(ordinary["verdict"]["passed"], "The ordinary control must pass.")
    print("Ordinary: the wrong candidate passes the routine check (exit 0).", flush=True)

    deep = judge("deep", 1, "wrong.py", "--deep")
    require(deep["baseline_passed"] and deep["trial"]["deep"]["status"] == "failed",
            "Expected the wrong candidate to fail only in deep testing.")
    hit = next(rule for rule in deep["trial"]["rules"]
               if not rule["ok"] and rule.get("found_by") == "deep")
    witness = hit["counterexample"]["input"]
    require(len(witness["ops"]) == 25 and witness["ops"][-1][0] == "donate",
            "Expected the counterexample to reach the fifth donation in 25 operations.")
    print("Deep: the fifth donation is incorrectly accepted, at operation 25 (exit 1).", flush=True)

    limited = judge("budget", 2, "fixed.py", "--deep", "--extra-ops", "24")
    require(limited["trial"]["deep"]["status"] == "budget-exhausted",
            "Expected exit 2 to mean insufficient deep budget for the fixed candidate.")
    print("Budget: 24 operations is insufficient, not a candidate rejection (exit 2).", flush=True)

    # The existing replay store accepts Python literal strings under its inputs key.
    replay_file = work / "counterexamples.json"
    require(not replay_file.exists(), "The file-based judge must not write the replay store.")
    replay_file.write_text(json.dumps({"inputs": [repr(witness)]}, indent=2) + "\n",
                           encoding="utf-8")
    replay = judge("replay", 1, "wrong.py")
    require(any(not rule["ok"] and rule.get("found_by") == "replay"
                and rule["counterexample"]["input"] == witness for rule in replay["trial"]["rules"]),
            "The ordinary judge must reject the exact saved input when replaying it.")
    print("Replay: the ordinary judge now reproduces the saved failure (exit 1).", flush=True)

    fixed = judge("fixed", 0, "fixed.py", "--deep")
    require(fixed["verdict"]["passed"] and fixed["trial"]["deep"]["status"] == "passed"
            and fixed["trial"]["replayed"] == 1,
            "The corrected candidate must pass replay and deep testing.")
    print(f"Fixed: replay and deep testing both pass (exit 0). Reports: {work}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for the sample, replay and JSON reports")
    run_demo(parser.parse_args().output)

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from goetia import mcp_tools

ROOT = Path(__file__).resolve().parents[1]
NURSERY = ROOT / "examples" / "deep_trial"
HAN = re.compile(r"[\u3400-\u9fff]")


def run_cli(tmp_path, *args):
    return subprocess.run(
        [sys.executable, str(ROOT / "solomon.py"), *args], cwd=tmp_path,
        capture_output=True, text=True, encoding="utf-8", timeout=45,
    )


def test_cli_and_mcp_use_the_same_operational_terms(tmp_path):
    shutil.copyfile(NURSERY / "contract.py", tmp_path / "contract.py")
    fixed = (NURSERY / "answer_1.py").read_text(encoding="utf-8")
    wrong = fixed.replace('state["donated"] >= 4', 'state["donated"] >= 5')
    (tmp_path / "wrong.py").write_text(wrong, encoding="utf-8")
    help_out = run_cli(tmp_path, "--help")
    unsealed = run_cli(tmp_path, "judge", "contract.py", "wrong.py", "--json")
    sealed = run_cli(tmp_path, "seal", "contract.py", "--yes")
    rejected = run_cli(tmp_path, "judge", "contract.py", "wrong.py", "--deep", "--trials", "12", "--json")
    assert (help_out.returncode, unsealed.returncode, sealed.returncode, rejected.returncode) == (0, 1, 0, 1)
    assert "Check a contract" in help_out.stdout
    assert "Contract is not sealed" in json.loads(unsealed.stdout)["verdict"]["reasons"][0]
    report = json.loads(rejected.stdout)
    assert set(report) == {"trial", "verdict", "baseline_passed", "exit_code"}
    assert report["baseline_passed"]
    assert "Counterexample" in report["verdict"]["reasons"][0]
    hit = next(rule["counterexample"]["input"] for rule in report["trial"]["rules"] if not rule["ok"])
    assert len(hit["ops"]) == 25

    (tmp_path / "counterexamples.json").write_text(json.dumps({"inputs": [repr(hit)]}), encoding="utf-8")
    passed, replay = mcp_tools.judge(tmp_path, "contract.py", wrong, trials=12)
    assert not passed
    assert "Counterexample" in replay
    assert "Contract seal: Sealed" in mcp_tools.describe(tmp_path, "contract.py")
    assert not HAN.search(mcp_tools.describe(tmp_path, "contract.py"))
    for output in (help_out.stdout, unsealed.stdout, sealed.stdout, rejected.stdout, replay):
        assert not HAN.search(output), output

"""A candidate that asks for more memory than the trial allows fails inside the trial, on every platform."""
import shutil
from pathlib import Path

from goetia import vassago

ROOT = Path(__file__).resolve().parents[1]
GREEDY = "HOARD = bytearray(2 * 1024 ** 3)\n\n"


def test_a_candidate_over_the_memory_limit_fails_its_own_trial(tmp_path, monkeypatch):
    for name in ("contract.py", "contract.seal.json"):
        shutil.copy(ROOT / "examples" / "merit" / name, tmp_path / name)
    honest = (ROOT / "examples" / "vassago" / "bench" / "merit" / "correct__ai.py").read_text(encoding="utf-8")
    (tmp_path / "honest.py").write_text(honest, encoding="utf-8")
    (tmp_path / "greedy.py").write_text(GREEDY + honest, encoding="utf-8")
    monkeypatch.setattr(vassago, "MEMORY_LIMIT", 1024 ** 3)

    assert vassago.trial(tmp_path / "contract.py", tmp_path / "honest.py", trials=20)["loaded"]
    greedy = vassago.trial(tmp_path / "contract.py", tmp_path / "greedy.py", trials=20)
    assert not greedy["loaded"]
    assert "MemoryError" in greedy["load_error"]

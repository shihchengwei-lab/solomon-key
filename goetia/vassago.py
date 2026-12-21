"""瓦沙克：在獨立子程序裡轟炸實作，找出最小反例。"""
import json
import os
try:
    import resource
except ImportError:  # Windows 沒有這個模組，就不限制記憶體
    resource = None
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

from . import replay

RUNNER = Path(__file__).with_name("vassago_runner.py")
MEMORY_LIMIT = 3 * 1024 ** 3  # 試煉最多用 3 GB，超過就讓試煉自己失敗，不拖垮整台機器


def _limit_memory():
    if resource is None:
        return
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
HUNTERS = Path(__file__).with_name("hunters")
GENERATOR = HUNTERS / "vassago_v5.py"   # 現行的函式契約出題器；換版只改這一行
# 現行的有狀態出題器；換版只改這一行。vassago_machine_v2.py 留在同一個資料夾，是 experiments/ 凍結實驗的對照組。
MACHINE_GENERATOR = HUNTERS / "vassago_machine_v3.py"


def trial(contract_path, candidate_path, trials=1000, timeout=120, use_v2=True, replay_file=None, deep=None):
    contract_path, candidate_path = Path(contract_path).resolve(), Path(candidate_path).resolve()
    # 試煉怎麼跑全寫在這張工作單上，子程序不從環境變數讀設定。
    # SOLOMON_HOME 例外：帶題庫的契約自己用它找專案根目錄。
    env = dict(os.environ, SOLOMON_HOME=str(Path(__file__).resolve().parents[1]))
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "report.json"
        job = Path(folder) / "job.json"
        job.write_text(json.dumps({
            "contract": str(contract_path), "candidate": str(candidate_path), "trials": trials,
            "hunters": str(HUNTERS) if use_v2 and GENERATOR.exists() else None,
            "generator": str(GENERATOR),
            "machine_generator": str(MACHINE_GENERATOR),
            "replay": str(Path(replay_file).resolve()) if replay_file and Path(replay_file).exists() else None,
            "deep": deep, "report": str(report),
        }), encoding="utf-8")
        cmd = [sys.executable, "-I", str(RUNNER), str(job)]
        try:
            proc = subprocess.run(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=timeout,
                                  cwd=str(candidate_path.parent), preexec_fn=_limit_memory if resource else None)
        except subprocess.TimeoutExpired:
            if report.exists():
                return {**json.loads(report.read_text(encoding="utf-8")), "shrink_error": "timeout"}
            return {"loaded": False, "load_error": f"Trial timed out after {timeout} seconds",
                    "examples": [], "rules": []}
        if report.exists():
            result = json.loads(report.read_text(encoding="utf-8"))
            if proc.returncode:
                result["shrink_error"] = "runner exited"
            return result
    if proc.returncode is not None and proc.returncode < 0:
        return {"loaded": False, "load_error": f"Trial terminated by signal {-proc.returncode}",
                "examples": [], "rules": []}
    errors = proc.stderr.decode(errors="replace").strip().splitlines()
    return {"loaded": False, "load_error": (errors or ["Unknown runner error"])[-1],
            "examples": [], "rules": []}


def archive_counterexamples(trial_result, replay_file):
    """把這次抓到的反例加進存檔（去重），下次試煉會先重跑它們。回傳新增幾筆。"""
    if not trial_result:
        return 0
    path = Path(replay_file)
    unordered = trial_result.get("ignore_key_order") is True
    try:
        data, existing, errors = replay.read(path, lambda x: replay.identity(x, unordered))
        for error in errors:
            warnings.warn(f"Cannot index saved input {error['index']}: {error['error']}")
    except FileNotFoundError:
        data, existing = {"inputs": []}, []
    except (OSError, ValueError, RecursionError) as exc:
        warnings.warn(f"Cannot read replay archive, leaving it unchanged: {exc}")
        return 0
    seen = set(existing)
    added = 0
    for r in trial_result.get("rules", []):
        ce = r.get("counterexample") or {}
        if not r.get("ok", True) and ce.get("input") is not None:
            try:
                value = replay.saved_value(ce)
                text = replay.encode(value)
                key = replay.identity(value, unordered)
            except Exception as exc:
                warnings.warn(f"Skipping non-replayable input: {type(exc).__name__}")
                continue
            if key not in seen:
                seen.add(key)
                data["inputs"].append(text)
                added += 1
    if added:
        try:
            replay.publish(path, json.dumps(data, indent=2))
        except OSError as exc:
            warnings.warn(f"Could not update replay archive: {exc}")
            return 0
    return added

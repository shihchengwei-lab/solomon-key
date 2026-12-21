"""瓦沙克：在獨立子程序裡轟炸實作，找出最小反例。"""
import json
import os
try:
    import resource
except ImportError:  # Windows 沒有這個模組，就不限制記憶體
    resource = None
import subprocess
import sys
from pathlib import Path

RUNNER = Path(__file__).with_name("vassago_runner.py")
MEMORY_LIMIT = 3 * 1024 ** 3  # 試煉最多用 3 GB，超過就讓試煉自己失敗，不拖垮整台機器


def _limit_memory():
    if resource is None:
        return
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
HUNTERS = Path(__file__).with_name("hunters")


def trial(contract_path, candidate_path, trials=1000, timeout=120, use_v2=True, replay_file=None, deep=None):
    contract_path, candidate_path = Path(contract_path).resolve(), Path(candidate_path).resolve()
    cmd = [sys.executable, "-I", str(RUNNER), str(contract_path), str(candidate_path), str(trials)]
    if use_v2 and (HUNTERS / "vassago_v4.py").exists():
        cmd.append(str(HUNTERS))
    env = dict(os.environ, SOLOMON_HOME=str(Path(__file__).resolve().parents[1]))
    env.pop("SOLOMON_REPLAY", None)
    env.pop("SOLOMON_DEEP_TRIAL", None)
    if deep is not None:
        env["SOLOMON_DEEP_TRIAL"] = json.dumps(deep)
    if replay_file and Path(replay_file).exists():
        env["SOLOMON_REPLAY"] = str(Path(replay_file).resolve())
    try:
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout,
                              cwd=str(Path(candidate_path).parent), preexec_fn=_limit_memory if resource else None)
    except subprocess.TimeoutExpired:
        return {"loaded": False, "load_error": f"Trial timed out after {timeout} seconds",
                "examples": [], "rules": []}
    lines = [l for l in proc.stdout.strip().splitlines() if l.startswith("{")]
    if proc.returncode is not None and proc.returncode < 0:
        return {"loaded": False, "load_error": f"Trial terminated by signal {-proc.returncode}",
                "examples": [], "rules": []}
    if proc.returncode != 0 or not lines:
        return {"loaded": False, "load_error": (proc.stderr.strip().splitlines() or ["Unknown runner error"])[-1],
                "examples": [], "rules": []}
    return json.loads(lines[-1])


def archive_counterexamples(trial_result, replay_file):
    """把這次抓到的反例加進存檔（去重），下次試煉會先重跑它們。回傳新增幾筆。"""
    if not trial_result:
        return 0
    path = Path(replay_file)
    data = {"inputs": []}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {"inputs": []}
    added = 0
    for r in trial_result.get("rules", []):
        ce = r.get("counterexample") or {}
        if not r.get("ok", True) and ce.get("input") is not None:
            key = repr(ce["input"])
            if key not in data["inputs"]:
                data["inputs"].append(key)
                added += 1
    if added:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return added

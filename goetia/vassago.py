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


def trial(contract_path, candidate_path, trials=1000, timeout=120, use_v2=True):
    contract_path, candidate_path = Path(contract_path).resolve(), Path(candidate_path).resolve()
    cmd = [sys.executable, "-I", str(RUNNER), str(contract_path), str(candidate_path), str(trials)]
    if use_v2 and (HUNTERS / "vassago_v2.py").exists():
        cmd.append(str(HUNTERS))
    env = dict(os.environ, SOLOMON_HOME=str(Path(__file__).resolve().parents[1]))
    try:
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout,
                              cwd=str(Path(candidate_path).parent), preexec_fn=_limit_memory if resource else None)
    except subprocess.TimeoutExpired:
        return {"loaded": False, "load_error": f"超過 {timeout} 秒沒跑完（可能是無窮迴圈）",
                "examples": [], "rules": []}
    lines = [l for l in proc.stdout.strip().splitlines() if l.startswith("{")]
    if proc.returncode is not None and proc.returncode < 0:
        return {"loaded": False, "load_error": f"試煉被系統中止（訊號 {-proc.returncode}），多半是記憶體用量太大",
                "examples": [], "rules": []}
    if proc.returncode != 0 or not lines:
        return {"loaded": False, "load_error": (proc.stderr.strip().splitlines() or ["未知錯誤"])[-1],
                "examples": [], "rules": []}
    return json.loads(lines[-1])

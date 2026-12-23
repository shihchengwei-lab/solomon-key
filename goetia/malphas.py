"""馬爾法斯（#39 Malphas）：把工匠寫的 Rust 蓋成封閉的 WebAssembly 模組。

《所羅門的小鑰匙》說馬爾法斯能「建造房屋與高塔」。這裡他把工匠的 solution.rs
和工具自己的外殼 rust/lib.rs 一起編譯成 wasm32-unknown-unknown 模組。
編譯在一個只放這兩個檔的暫存資料夾裡做，環境變數只留找得到編譯器的那幾個。
蓋好之後交給安杜馬利烏士驗：編譯時讀過哪些檔、用過哪些環境變數、模組要求哪些外部匯入。
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

SHELL = Path(__file__).with_name("rust") / "lib.rs"
TARGET = "wasm32-unknown-unknown"
KEEP_ENV = ("PATH", "HOME", "RUSTUP_HOME", "CARGO_HOME", "RUSTUP_TOOLCHAIN")


def available():
    """這台機器能不能蓋：要有 rustc、wasm32 目標和 Python 的 wasmtime。"""
    if shutil.which("rustc") is None:
        return False
    try:
        import wasmtime  # noqa: F401
    except ImportError:
        return False
    out = subprocess.run(["rustc", "--print", "sysroot"], capture_output=True, text=True)
    sysroot = Path(out.stdout.strip())
    return (sysroot / "lib" / "rustlib" / TARGET).is_dir()


def build(code, out_wasm, timeout=180):
    """編譯成功回傳 {"ok": True, "wasm": 路徑, "deps": [...], "env": [...]}；失敗回傳 ok False 和錯誤摘要。"""
    out_wasm = Path(out_wasm)
    with tempfile.TemporaryDirectory(prefix="malphas-") as tmp:
        tmp = Path(tmp)
        shutil.copyfile(SHELL, tmp / "lib.rs")
        (tmp / "solution.rs").write_text(code, encoding="utf-8")
        env = {k: os.environ[k] for k in KEEP_ENV if k in os.environ}
        cmd = ["rustc", "--edition", "2021", "--crate-type", "cdylib", "--crate-name", "candidate",
               "--target", TARGET, "-C", "opt-level=2", "-C", "panic=abort", "-C", "debuginfo=0",
               "-C", "strip=symbols", "--error-format", "short",
               "--emit", "link,dep-info", "-o", "candidate.wasm", "lib.rs"]
        try:
            proc = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"ok": False, "errors": [f"the build took longer than {timeout} seconds"]}
        if proc.returncode != 0:
            lines = [l.replace(str(tmp) + "/", "") for l in proc.stderr.splitlines()
                     if l.strip() and not l.startswith(("note:", "warning"))]
            return {"ok": False, "errors": lines[:12] or ["the build failed"]}
        deps, envs = _read_depinfo(tmp / "candidate.d", tmp)
        out_wasm.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tmp / "candidate.wasm", out_wasm)
    return {"ok": True, "wasm": str(out_wasm), "deps": deps, "env": envs}


def _read_depinfo(path, tmp):
    """dep-info 會列出編譯時讀過的每一個原始檔（include_str! 讀的檔也算），以及用過的環境變數。"""
    deps, envs = set(), set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# env-dep:"):
            envs.add(line[len("# env-dep:"):].split("=", 1)[0])
        elif ":" in line and not line.startswith("#"):
            _, _, rest = line.partition(":")
            for p in rest.split():
                q = Path(p)
                q = q if q.is_absolute() else Path(tmp) / q
                try:
                    deps.add(str(q.resolve().relative_to(Path(tmp).resolve())))
                except ValueError:
                    deps.add(str(q))
    return sorted(deps), sorted(envs)

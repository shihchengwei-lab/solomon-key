"""打包相關：版本號一致、套件附帶的範例跟原檔一樣、編譯快取放不進套件時會改放別處。"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import goetia
from goetia import andromalius, bathin

ROOT = Path(__file__).resolve().parents[1]


class PackagingTests(unittest.TestCase):
    def test_version_is_the_same_everywhere(self):
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{goetia.__version__}"', pyproject)
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        first = re.search(r"^## \[?v?(\d+\.\d+\.\d+)", changelog, re.M)
        self.assertIsNotNone(first)
        self.assertEqual(first.group(1), goetia.__version__)

    def test_bundled_example_matches_the_original(self):
        self.assertEqual((ROOT / "goetia/templates/offering_contract.py").read_bytes(),
                         (ROOT / "examples/offering/contract.py").read_bytes())

    @unittest.skipUnless((ROOT / ".git").exists() and shutil.which("git"), "requires a Git checkout")
    def test_seals_survive_autocrlf_checkout(self):
        # Preserve empty Git config values after Windows environment mocks.
        env = os.environ.copy()
        seals = subprocess.check_output(
            ["git", "ls-files", "-z", "*.seal.json"], cwd=ROOT, env=env
        ).decode("utf-8").split("\0")[:-1]
        self.assertTrue(seals)
        contracts = [s.removesuffix(".seal.json") + ".py" for s in seals]
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            subprocess.run(
                ["git", "-c", "core.autocrlf=true", "checkout-index",
                 f"--prefix={target.as_posix()}/", "--", *seals, *contracts],
                cwd=ROOT, env=env, check=True,
            )
            broken = [p for p in contracts if andromalius.check_seal(target / p)]
            self.assertEqual(broken, [])

    def test_build_cache_falls_back_when_package_folder_is_not_writable(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / "not-a-folder"
            blocker.write_text("x")
            with patch.object(bathin, "BUILD_DIR", blocker / "build"), \
                    patch.dict(os.environ, {"XDG_CACHE_HOME": str(Path(tmp) / "cache")}):
                self.assertEqual(bathin._build_dir(), Path(tmp) / "cache" / "solomon-key")


if __name__ == "__main__":
    unittest.main()

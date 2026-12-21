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

    def test_install_commands_name_the_current_release(self):
        pins = {}
        for doc in [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]:
            found = re.findall(r"solomon-key(?:\.git)?@v(\d+\.\d+\.\d+)", doc.read_text(encoding="utf-8"))
            if found and doc.name != "HISTORY.md":
                pins[doc.name] = set(found)
        self.assertIn("README.md", pins)
        self.assertEqual(pins, {name: {goetia.__version__} for name in pins})

    def test_changelog_check_names_unrecorded_shipped_changes(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("check_changelog", ROOT / "tools" / "check_changelog.py")
        check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check)
        code = ["goetia/seal.py", "solomon.py", "tests/test_core.py", "goetia/hunters/archive/zagan_v1.py"]
        self.assertEqual(check.missing(code, "fix the seal"), ["goetia/seal.py", "solomon.py"])
        self.assertEqual(check.missing(code + ["CHANGELOG.md"], "fix the seal"), [])
        self.assertEqual(check.missing(code, "rename a local\n\n[skip changelog]"), [])
        self.assertEqual(check.missing(["docs/GUIDE.md", "tests/test_core.py"], ""), [])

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

    @unittest.skipUnless((ROOT / ".git").exists() and shutil.which("git"), "requires a Git checkout")
    def test_no_tracked_text_file_can_be_checked_out_with_crlf(self):
        # Sealed contracts and benchmark fixtures are fingerprinted by their bytes.
        listing = subprocess.check_output(["git", "ls-files", "--eol"], cwd=ROOT, env=os.environ.copy()).decode("utf-8")
        convertible = []
        for line in listing.splitlines():
            info, name = line.split("\t", 1)
            index, _worktree, attributes = info.split(None, 2) if info.count(" ") else (info, "", "")
            if index in ("i/lf", "i/none") and "eol=lf" not in attributes:
                convertible.append(name)
        self.assertEqual(convertible, [])

    def test_build_cache_falls_back_when_package_folder_is_not_writable(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / "not-a-folder"
            blocker.write_text("x")
            with patch.object(bathin, "BUILD_DIR", blocker / "build"), \
                    patch.dict(os.environ, {"XDG_CACHE_HOME": str(Path(tmp) / "cache")}):
                self.assertEqual(bathin._build_dir(), Path(tmp) / "cache" / "solomon-key")


if __name__ == "__main__":
    unittest.main()

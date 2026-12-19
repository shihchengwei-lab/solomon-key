"""工具自己的測試。只用標準函式庫 unittest，加上 requirements.txt 裡的 hypothesis。

跑法（在專案根目錄）：python3 -m unittest discover tests
所有測試都在暫存夾的複本上跑，不會動到 examples/ 裡封好的契約。
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from goetia import andromalius, caim, contract, orobas, seal, vassago  # noqa: E402

OFFERING = ROOT / "examples" / "offering"
BENCH = ROOT / "examples" / "vassago" / "bench" / "offering"

GOOD = '''def split_offering(total, temples):
    base, extra = divmod(total, temples)
    return [base + 1 if i < extra else base for i in range(temples)]
'''


class TempContract(unittest.TestCase):
    """每個測試拿到 offering 契約的乾淨複本（沒有封印、可寫）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.contract = self.tmp / "contract.py"
        shutil.copyfile(OFFERING / "contract.py", self.contract)
        self.contract.chmod(0o644)

    def tearDown(self):
        for p in self.tmp.rglob("*"):
            try:
                p.chmod(0o644)
            except OSError:
                pass
        shutil.rmtree(self.tmp, ignore_errors=True)


class SealTests(TempContract):
    def test_unsealed_contract_is_refused(self):
        self.assertTrue(andromalius.check_seal(self.contract))

    def test_seal_then_check_passes(self):
        self.assertTrue(seal.seal(self.contract, assume_yes=True, sealed_by="測試"))
        self.assertEqual(andromalius.check_seal(self.contract), [])

    def test_edit_after_seal_is_caught(self):
        seal.seal(self.contract, assume_yes=True, sealed_by="測試")
        self.contract.chmod(0o644)
        self.contract.write_text(self.contract.read_text(encoding="utf-8") + "\n# 偷改\n", encoding="utf-8")
        self.assertTrue(andromalius.check_seal(self.contract))

    def test_fingerprint_is_stable(self):
        self.assertEqual(contract.fingerprint(self.contract), contract.fingerprint(self.contract))


class AndromaliusTests(unittest.TestCase):
    def test_clean_code_passes(self):
        self.assertEqual(andromalius.scan_code(GOOD, "split_offering"), [])

    def test_forbidden_import(self):
        self.assertTrue(andromalius.scan_code("import os\n" + GOOD, "split_offering"))

    def test_dunder_access(self):
        code = GOOD + "\nx = split_offering.__code__\n"
        self.assertTrue(andromalius.scan_code(code, "split_offering"))

    def test_missing_function(self):
        self.assertTrue(andromalius.scan_code("def other():\n    return 1\n", "split_offering"))

    def test_syntax_error(self):
        self.assertTrue(andromalius.scan_code("def split_offering(:\n", "split_offering"))


class VassagoTests(TempContract):
    def test_correct_version_passes(self):
        r = vassago.trial(self.contract, BENCH / "correct__loop.py", trials=100)
        self.assertTrue(r["loaded"])
        self.assertTrue(all(x["ok"] for x in r["rules"]))
        self.assertTrue(all(x["ok"] for x in r["examples"]))

    def test_wrong_version_is_caught(self):
        r = vassago.trial(self.contract, BENCH / "wrong__no_remainder.py", trials=100)
        broken = [x for x in r["rules"] if not x["ok"]] + [x for x in r["examples"] if not x["ok"]]
        self.assertTrue(broken)

    def test_same_input_same_result(self):
        a = vassago.trial(self.contract, BENCH / "wrong__no_remainder.py", trials=100)
        b = vassago.trial(self.contract, BENCH / "wrong__no_remainder.py", trials=100)
        self.assertEqual(orobas.judge([], [], a), orobas.judge([], [], b))


class ReplayTests(TempContract):
    def test_counterexample_is_archived_and_replayed(self):
        replay = self.tmp / "counterexamples.json"
        wrong = BENCH / "wrong__no_remainder.py"
        first = vassago.trial(self.contract, wrong, trials=100, replay_file=replay)
        self.assertGreater(vassago.archive_counterexamples(first, replay), 0)
        self.assertTrue(json.loads(replay.read_text(encoding="utf-8"))["inputs"])
        second = vassago.trial(self.contract, wrong, trials=100, replay_file=replay)
        self.assertGreater(second.get("replayed", 0), 0)
        self.assertIn("replay", [x.get("found_by") for x in second["rules"] if not x["ok"]])

    def test_archive_does_not_duplicate(self):
        replay = self.tmp / "counterexamples.json"
        r = vassago.trial(self.contract, BENCH / "wrong__no_remainder.py", trials=100)
        vassago.archive_counterexamples(r, replay)
        self.assertEqual(vassago.archive_counterexamples(r, replay), 0)


class OrobasTests(unittest.TestCase):
    def test_all_clear_passes(self):
        trial = {"loaded": True, "examples": [], "rules": [{"id": "R1", "text": "t", "ok": True}]}
        self.assertTrue(orobas.judge([], [], trial)["passed"])

    def test_any_problem_fails(self):
        self.assertFalse(orobas.judge(["契約還沒封印"], [], None)["passed"])
        self.assertFalse(orobas.judge([], ["第 1 行引入了不允許的模組 os"], None)["passed"])


class CaimTests(unittest.TestCase):
    def test_draft_has_gaps(self):
        _, gaps = caim.audit(contract.load(OFFERING / "contract_draft.py"))
        self.assertTrue(gaps)

    def test_full_contract_has_no_gaps(self):
        conflicts, gaps = caim.audit(contract.load(OFFERING / "contract.py"))
        self.assertEqual((conflicts, gaps), ([], []))


class ZaganTests(unittest.TestCase):
    def test_shrink_removes_dead_code_and_keeps_behavior(self):
        from goetia import zagan
        code = "import math\n\ndef f(x):\n    return x * 2\n    x = 3\n"
        out = zagan.shrink(code)
        self.assertLess(zagan.size(out), zagan.size(code))
        ns = {}
        exec(out, ns)
        self.assertEqual(ns["f"](4), 8)

    def test_shrink_leaves_minimal_code_alone(self):
        from goetia import zagan
        code = "def f(x):\n    return x + 1\n"
        self.assertEqual(zagan.shrink(code), code)


class DantalionTests(unittest.TestCase):
    def test_real_contracts_pass_draft_scan(self):
        from goetia import dantalion
        for name in ("offering", "merit", "poe"):
            code = (ROOT / "examples" / name / "contract.py").read_text(encoding="utf-8")
            self.assertEqual(dantalion.scan_draft(code), [], name)

    def test_draft_that_patches_hypothesis_is_blocked(self):
        from goetia import dantalion
        code = (ROOT / "examples" / "offering" / "contract.py").read_text(encoding="utf-8")
        code = code.replace("from hypothesis import strategies as st",
                            "from hypothesis import strategies as st\nst.integers = lambda *a, **k: st.just(0)", 1)
        self.assertTrue(dantalion.scan_draft(code))


class BathinTests(unittest.TestCase):
    TOGGLE = {"start": "a", "edges": {"a": {"O": "b", "C": "a", ".": "a"}, "b": {"O": "b", "C": "a", ".": "b"}}}

    def _plan(self, seed):
        from goetia import bathin
        m = self.TOGGLE
        return bathin.plan(m["start"], ".OC", lambda s, e: m["edges"][s][e], seed)

    def test_deck_shape_and_alphabet(self):
        from goetia import bathin
        deck = self._plan(3)
        self.assertEqual(len(deck), bathin.SLOTS)
        self.assertTrue(all(len(t) == bathin.WIDTH and set(t) <= set(".OC") for t in deck))

    def test_same_seed_same_deck(self):
        self.assertEqual(self._plan(5), self._plan(5))

    def test_covers_every_transition(self):
        m = self.TOGGLE
        seen = set()
        for trace in self._plan(7):
            s = m["start"]
            for e in trace:
                if e != ".":
                    seen.add((s, e))
                s = m["edges"][s][e]
        self.assertEqual(seen, {("a", "O"), ("a", "C"), ("b", "O"), ("b", "C")})


if __name__ == "__main__":
    unittest.main()

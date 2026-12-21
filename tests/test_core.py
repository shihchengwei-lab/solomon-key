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


    def test_recorded_paths_are_the_same_on_every_platform(self):
        self.assertEqual(contract.relative(OFFERING / "contract.py"), "examples/offering/contract.py")
        self.assertEqual(contract.relative(self.contract), "contract.py")
        recorded = [json.loads(p.read_text(encoding="utf-8"))["contract"] for p in ROOT.glob("examples/*/*.seal.json")]
        self.assertTrue(recorded)
        self.assertEqual([r for r in recorded if "\\" in r], [])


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

    def test_both_generations_give_legal_repeatable_decks(self):
        from goetia import bathin, malphas
        m = self.TOGGLE
        engines = ["python"] + (["rust"] if malphas.available() else [])
        for engine in engines:
            a = bathin.plan(m["start"], ".OC", lambda s, e: m["edges"][s][e], 4, engine=engine)
            b = bathin.plan(m["start"], ".OC", lambda s, e: m["edges"][s][e], 4, engine=engine)
            self.assertEqual(a, b)
            self.assertEqual(len(a), bathin.SLOTS)
            self.assertTrue(all(len(t) == bathin.WIDTH and set(t) <= set(".OC") for t in a))


def _rust_ready():
    from goetia import malphas
    return malphas.available()


@unittest.skipUnless(_rust_ready(), "沒有 rustc、wasm32 目標或 wasmtime")
class RustTriangleTests(unittest.TestCase):
    HEAD = "use crate::Value;\npub fn solve(input: &Value) -> Value {\n"

    def _build(self, body, prefix=""):
        import tempfile
        from goetia import andromalius, malphas
        code = prefix + self.HEAD + body + "\n}\n"
        d = tempfile.mkdtemp()
        b = malphas.build(code, Path(d) / "c.wasm")
        return code, b, (andromalius.check_build(b) if b["ok"] else None)

    def test_offering_runs_in_triangle(self):
        from goetia import triangle
        code, b, post = self._build("let t = input.get(\"total\").as_i64(); let n = input.get(\"temples\").as_i64();\n"
                                    "Value::from((0..n).map(|i| t / n + if i < t % n { 1 } else { 0 }).collect::<Vec<i64>>())")
        self.assertTrue(b["ok"])
        self.assertEqual(post, [])
        f = triangle.summon(b["wasm"], ["total", "temples"])
        self.assertEqual(f(10, 3), [4, 3, 3])
        self.assertEqual(f(total=2, temples=5), [1, 1, 0, 0, 0])

    def test_panic_becomes_a_crash_with_its_message(self):
        from goetia import triangle
        code, b, post = self._build("Value::from(1 / input.get(\"x\").as_i64())")
        f = triangle.summon(b["wasm"], ["x"])
        with self.assertRaisesRegex(triangle.Broke, "divide by zero"):
            f(0)

    def test_compile_time_peeking_is_caught(self):
        from goetia import andromalius
        for body in ("Value::from(include_str!(\"/etc/hostname\"))", "Value::from(env!(\"HOME\"))"):
            code, b, post = self._build(body)
            self.assertTrue(andromalius.scan_rust(code))
            self.assertTrue(post)  # 就算原始碼檢查漏掉，編譯紀錄也會露餡

    def test_alias_of_include_is_caught_by_build_record(self):
        code, b, post = self._build("Value::from(grab!(\"/etc/hostname\"))", "use std::include_str as grab;\n")
        self.assertTrue(post)

    def test_unsafe_and_imports_do_not_build(self):
        code, b, post = self._build("Value::from(unsafe { host() })", "extern \"C\" { fn host() -> i64; }\n")
        self.assertFalse(b["ok"])

    def test_endless_loop_runs_out_of_fuel(self):
        from goetia import triangle
        code, b, post = self._build("let n = input.get(\"x\").as_i64(); let mut i = 0i64; while i != n - 1 { i += 2; } Value::from(i)")
        f = triangle.summon(b["wasm"], ["x"], fuel=50_000_000)
        with self.assertRaises(triangle.Broke):
            f(2)

    def test_every_call_is_a_fresh_module(self):
        from goetia import triangle
        prefix = "use std::sync::atomic::{AtomicI64, Ordering};\nstatic N: AtomicI64 = AtomicI64::new(0);\n"
        code, b, post = self._build("Value::from(N.fetch_add(1, Ordering::SeqCst))", prefix)
        f = triangle.summon(b["wasm"], [])
        self.assertEqual([f(), f(), f()], [0, 0, 0])


class DantalionAskTests(unittest.TestCase):
    """第十六輪：兩份讀法、最多一題、固定咒文。"""

    def _interview(self, tmp):
        from unittest import mock
        from goetia import dantalion, marbas
        out = Path(tmp) / "contract.py"
        medium = marbas.ScriptedMedium(ROOT / "examples" / "grade" / "script")
        with mock.patch("sys.stdin") as fake:
            fake.isatty.return_value = False
            dantalion.interview("把成績四捨五入成整數", medium, out)
        return out

    def test_one_question_then_complete(self):
        import json
        from goetia import caim, contract, dantalion
        with tempfile.TemporaryDirectory() as tmp:
            out = self._interview(tmp)
            ask = json.loads(out.with_name("contract.ask.json").read_text(encoding="utf-8"))
            self.assertNotEqual(ask["a"], ask["b"])
            self.assertTrue(dantalion.choose(out, "A"))
            mod = contract.load(out)
            self.assertIn((eval(ask["input"]), eval(ask["a"])), mod.EXAMPLES)
            self.assertEqual(caim.audit(mod)[0], [])

    def test_conjuration_catches_unstated_misbehaviour(self):
        from goetia import dantalion
        with tempfile.TemporaryDirectory() as tmp:
            out = self._interview(tmp)
            dantalion.choose(out, "A")
            bad = {
                "C2": "seen = []\ndef round_score(score):\n    seen.append(1)\n    return int(score * 10 + 5) // 10 + len(seen) % 2\n",
                "C4": "def round_score(score):\n    return float(int(score * 10 + 5) // 10)\n",
            }
            for clause, code in bad.items():
                cand = Path(tmp) / f"bad_{clause}.py"
                cand.write_text(code, encoding="utf-8")
                r = vassago.trial(out, cand, 200)
                failed = {x["id"] for x in r["rules"] if not x["ok"]}
                self.assertIn(clause, failed, clause)


class CrocellTests(unittest.TestCase):
    REF = {"start": "a", "observe": {"a": "closed", "b": "open"},
           "edges": {"a": {".": "a", "O": "b", "C": "a"}, "b": {".": "b", "O": "b", "C": "a"}}}

    def test_exposing_length(self):
        from goetia import crocell
        renamed = {"start": "x", "observe": {"x": "closed", "y": "open"},
                   "edges": {"x": {".": "x", "O": "y", "C": "x"}, "y": {".": "y", "O": "y", "C": "x"}}}
        stuck = {"start": "a", "observe": self.REF["observe"],
                 "edges": {"a": {".": "a", "O": "b", "C": "a"}, "b": {".": "b", "O": "b", "C": "b"}}}
        self.assertIsNone(crocell.exposing_length(self.REF, renamed, ".OC"))
        self.assertEqual(crocell.exposing_length(self.REF, stuck, ".OC"), 2)

    def test_labels(self):
        from goetia import crocell
        data = {"g": {"seeds": [1, 2], "tasks": {"t": {"alphabet": ".OC", "model": self.REF}},
                      "cases": {"t": [{"id": "deep", "family": "deep", "model": self.REF},
                                      {"id": "x", "family": "x", "model": self.REF}]}}}
        lengths = {("g", "t", "deep"): 12, ("g", "t", "x"): 2}
        from unittest import mock
        with mock.patch.object(crocell, "family_lengths", return_value=lengths):
            rows = crocell.label(data, {"g/t/1": ["x"], "g/t/2": []}, 12)
        kinds = {r["family"]: r["kind"] for r in rows}
        self.assertEqual(kinds, {"deep": "太深", "x": "不穩"})
        with mock.patch.object(crocell, "family_lengths", return_value=lengths):
            rows = crocell.label(data, {"g/t/1": [], "g/t/2": []}, 12)
        self.assertEqual({r["family"]: r["kind"] for r in rows}["x"], "全漏但不深")

    def test_bathin_bench_has_one_bug_at_full_depth(self):
        import json
        from goetia import crocell
        data = json.loads((ROOT / "examples" / "bathin" / "bench" / "tasks.json").read_text(encoding="utf-8"))
        deep = [k for k, n in crocell.family_lengths(data).items() if n >= 12]
        self.assertEqual(deep, [("match2", "vending", "sold-out")])


if __name__ == "__main__":
    unittest.main()

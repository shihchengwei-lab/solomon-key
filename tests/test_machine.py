"""有狀態的契約：一連串操作的判題、挑漏洞和作弊檢查。"""
import contextlib
import importlib.util
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from goetia import andromalius, caim, contract, machine, mcp_tools, seal

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/incense_stage/contract.py"
SCRIPTED = ROOT / "examples/incense_stage/scripted"
GOOD = (SCRIPTED / "attempt_3.py").read_text(encoding="utf-8")
OFF_BY_ONE = (SCRIPTED / "attempt_1.py").read_text(encoding="utf-8")
FIFTH_LOST = (SCRIPTED / "attempt_2.py").read_text(encoding="utf-8")
GLOBAL_STATE = """TOTAL = [0]

def start(thresholds):
    return {"t": list(thresholds)}

def offer(state, amount):
    if amount < 1:
        raise ValueError("x")
    TOTAL[0] += amount
    return state, TOTAL[0]

def incense(state):
    return TOTAL[0]

def stage(state):
    return sum(1 for t in state["t"] if TOTAL[0] >= t)
"""


def _load(path):
    spec = importlib.util.spec_from_file_location("incense_contract", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class MachineContractTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "c").mkdir()
        self.contract = self.root / "c" / "contract.py"
        shutil.copyfile(EXAMPLE, self.contract)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(seal.seal(self.contract, True, "test"))

    def judge(self, code):
        return mcp_tools.judge(self.root, "c/contract.py", code, trials=100)

    def test_loads_and_shows_commands_and_examples(self):
        mod = contract.load(self.contract)
        self.assertTrue(machine.is_machine(mod))
        view = contract.public_view(mod)
        self.assertIn("offer(amount=12) → returned 12", view)
        self.assertIn("raised ValueError", view)
        self.assertIn("M2", view)

    def test_right_code_passes(self):
        ok, text = self.judge(GOOD)
        self.assertTrue(ok, text)

    def test_wrong_threshold_fails_with_short_sequence(self):
        ok, text = self.judge(OFF_BY_ONE)
        self.assertFalse(ok)
        self.assertIn("R4", text)
        self.assertIn("start(thresholds=", text)

    def test_bug_that_needs_five_steps_is_caught(self):
        ok, text = self.judge(FIFTH_LOST)
        self.assertFalse(ok)
        self.assertIn("R2", text)
        self.assertEqual(text.split("R2")[1].split("; candidate")[0].count("offer("), 5)

    def test_hidden_module_state_breaks_repeatability(self):
        ok, text = self.judge(GLOBAL_STATE)
        self.assertFalse(ok)
        self.assertIn("M2", text)

    def test_missing_query_is_blocked_before_trial(self):
        code = GOOD.replace("def stage(state):", "def level(state):")
        self.assertIn("Missing required function: stage", andromalius.scan_machine(code, machine.function_names(_load(EXAMPLE))))

    def test_unlisted_error_counts_as_failure(self):
        ok, text = self.judge(GOOD.replace("raise ValueError", "raise KeyError"))
        self.assertFalse(ok)
        self.assertIn("KeyError", text)


class MachineAuditTests(unittest.TestCase):
    def audit(self, mod):
        return caim.audit(mod)

    def test_example_contract_has_no_gaps(self):
        self.assertEqual(self.audit(_load(EXAMPLE)), ([], []))

    def test_dropping_the_stage_rule_leaves_a_gap(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "contract.py"
            path.write_text(Path(EXAMPLE).read_text(encoding="utf-8")
                            + '\nRULES = [r for r in RULES if r["id"] != "R4"]\n', encoding="utf-8")
            conflicts, gaps = self.audit(_load(path))
        self.assertEqual(conflicts, [])
        self.assertTrue(any("query stage" in where for where, _e, _m in gaps))

    def test_rules_changed_only_in_memory_are_refused(self):
        mod = _load(EXAMPLE)
        mod.RULES = [r for r in mod.RULES if r["id"] != "R4"]
        with self.assertRaisesRegex(ValueError, "not the rules being audited"):
            self.audit(mod)

    def test_example_that_breaks_a_rule_is_a_conflict(self):
        mod = _load(EXAMPLE)
        mod.EXAMPLES = [dict(mod.EXAMPLES[0], start={"incense": 0, "stage": 1})]
        conflicts, _gaps = self.audit(mod)
        self.assertEqual(conflicts[0][2], ["R1"])


if __name__ == "__main__":
    unittest.main()


class DevotionBenchTests(unittest.TestCase):
    """《願行》虔誠度五階段：封印的契約要揭穿題庫裡每個錯誤版本，而且不誤判正確版本。"""

    def test_bench_scores(self):
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import score_bench
        out, rows = score_bench.score(ROOT / "examples/devotion/contract.py", ROOT / "examples/devotion/bench", 150)
        self.assertEqual(out["gate"][0], out["gate"][1], rows)
        self.assertEqual(out["heldout"][0], out["heldout"][1], rows)
        self.assertEqual(out["legit"][0], out["legit"][1], rows)


class MachinePlannerTests(unittest.TestCase):
    """瓦沙克有狀態出題器第 1 代：每條規則只測 200 組時，難題庫也要大多抓得到。"""

    def test_hard_bench_with_planner(self):
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import score_bench
        out, rows = score_bench.score(ROOT / "examples/devotion/contract.py",
                                      ROOT / "examples/devotion/bench_hard", 200)
        self.assertGreaterEqual(out["hard"][0], 9, rows)

    def test_planner_only_uses_pool_values(self):
        pool = machine.sample_pool(_load(EXAMPLE))
        spec = importlib.util.spec_from_file_location("planner", ROOT / "goetia/hunters/vassago_machine_v2.py")
        planner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(planner)
        plans = planner.plan_sequences(pool, 50, 0)
        self.assertEqual(len(plans), 50)
        self.assertTrue(all(machine.valid_plan(pool, p) for p in plans))


class FramedContractTests(unittest.TestCase):
    """附框架的有狀態契約：工匠只寫小函式，框架負責的錯寫不出來，偷記狀態的小函式被擋下。"""


    def test_pure_scan_blocks_builtin_shadowing(self):
        from goetia import andromalius
        self.assertTrue(andromalius.scan_pure("def dict(*a, **k):\n    return {}\n"))
        self.assertTrue(andromalius.scan_pure("from math import floor as type\n"))
        self.assertEqual(andromalius.scan_pure("def reached(threshold, devotion):\n    return devotion >= threshold\n"), [])
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "c").mkdir()
        shutil.copyfile(ROOT / "examples/devotion_framed/contract.py", self.root / "c" / "contract.py")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(seal.seal(self.root / "c" / "contract.py", True, "test"))
        self.hooks = ROOT / "examples/devotion/frame/hooks"

    def judge(self, name):
        return mcp_tools.judge(self.root, "c/contract.py", (self.hooks / f"{name}.py").read_text(encoding="utf-8"), 100)

    def test_reference_hooks_pass(self):
        ok, text = self.judge("legit__reference")
        self.assertTrue(ok, text)

    def test_hidden_counter_is_blocked(self):
        for name in ("eighth_walk_dropped", "devotion_cap_global"):
            ok, text = self.judge(name)
            self.assertFalse(ok)
            self.assertIn("module scope", text)

    def test_hook_bug_is_caught(self):
        ok, text = self.judge("strict_second_threshold")
        self.assertFalse(ok)

    def test_pure_check(self):
        self.assertTrue(andromalius.scan_pure("def f(x, acc=[]):\n    return x\n"))
        self.assertTrue(andromalius.scan_pure("import math\ndef f(x):\n    math.tau = x\n    return 1\n"))
        self.assertEqual(andromalius.scan_pure("N = (1, -2)\ndef f(x):\n    y = [0]\n    y[0] += x\n    return y[0]\n"), [])

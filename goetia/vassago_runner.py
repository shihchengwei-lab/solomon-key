"""瓦沙克的實地試煉。子程序將判決寫入工作單指定的檔案；沒指定時印到標準輸出。

用法：python3 -I vassago_runner.py <工作單.json>
工作單欄位：contract、candidate、trials 必填；hunters（填了才用出題器補試；子程序只看有沒有填，不讀這個資料夾）、generator、machine_generator（函式契約與有狀態契約各自的出題器檔案）、replay（反例存檔）、
deep（深度試煉的預算）、report（判決要寫到哪）沒有就填 null。試煉的設定只從工作單來。
"""
import copy
import importlib.util
import json
import sys
from pathlib import Path


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Broken(Exception):
    def __init__(self, inp, out, crash=None):
        super().__init__("broken")
        self.inp, self.out, self.crash = inp, out, crash


mach = None
machine_contract = None


def machine_plans(f, n):
    """有狀態契約：現行出題器（檔案 f，由工作單的 machine_generator 指定）從契約素材排出 n 串操作。
    指令名稱先換成代號再交給它，排出來的值必須原封不動取自素材，不合格的整串丟掉。"""
    import os
    if not f or not os.path.exists(f):
        return []
    pool = mach.sample_pool(machine_contract)
    names = {k: f"c{i}" for i, k in enumerate(pool["commands"], 1)}
    back = {v: k for k, v in names.items()}
    anon = {"init": pool["init"], "commands": {names[k]: v for k, v in pool["commands"].items()},
            "max_steps": pool["max_steps"]}
    plans = load(f, "vassago_machine_current").plan_sequences(copy.deepcopy(anon), n, 0)
    out = []
    for s in plans if isinstance(plans, list) else []:
        try:
            real = {"init": s["init"], "ops": [[back[op], arg] for op, arg in s["ops"]]}
        except Exception:
            continue
        if mach.valid_plan(pool, real):
            out.append(mach.as_input(real))
    return mach.filter_finite_inputs(machine_contract, out)


def check(rule, inp, out, crash):
    if crash is not None:
        return False, crash
    try:
        return bool(rule["check"](copy.deepcopy(inp), copy.deepcopy(out))), None
    except Exception as exc:
        if mach is not None and isinstance(exc, mach.Broken):
            return False, MachineFailure(exc, phase="check")
        return False, f"Rule check raised {type(exc).__name__}: {exc}"


def deletions(ops):
    # Singles first, then adjacent pairs and pairs with one intervening step.
    for gap in (0, 1, 2):
        for i in range(len(ops) - gap - 1, -1, -1):
            yield ops[:i] + ops[i + 1:i + gap] + ops[i + gap + 1:]


class MachineFailure(str):
    """Keep the report's display string separate from the failing operation."""
    def __new__(cls, error, *, phase):
        prefix = "Rule check raised " if phase == "check" else ""
        message = super().__new__(cls, f"{prefix}Broken: {error}")
        message.identity = (phase, error.identity)
        return message


def failure_kind(crash):
    return crash.identity if isinstance(crash, MachineFailure) else crash


def shrink_ops(rule, call, confirmed, budget=200):
    """Keep only snapshots. Subsequent calls may mutate earlier return values."""
    original = failure_kind(confirmed["crash"])
    while budget > 0:
        inp = confirmed["input"]
        for ops in deletions(inp["ops"]):
            if not budget:
                return confirmed
            budget -= 1
            candidate = {**inp, "ops": ops}
            output, error = call(candidate)
            passed, error = check(rule, candidate, output, error)
            if not passed and failure_kind(error) == original:
                confirmed = evidence(candidate, output, error)
                break
        else:
            break
    return confirmed


def evidence(inp, out, crash):
    ce = {"input": inp, "got": repr(out), "crash": crash}
    if mach is not None:
        ce["shown"] = mach.show_ops(inp["init"], inp["ops"])
        if crash is None:
            ce["trace"] = mach.describe_trace(out)
    return ce


def first_failure(rule, call, inputs, pending=None):
    for inp in inputs:
        out, crash = call(inp)
        passed, crash = check(rule, inp, out, crash)
        if passed:
            continue
        ce = evidence(inp, out, crash)
        if pending is not None and inp["ops"]:
            pending.append((ce, rule))
        return ce


def run_deep(options, result, rules, call):
    """After the unchanged baseline, apply the same rules to explicit extra routes."""
    import os
    if (not all(r["ok"] for r in result["rules"])
            or not all(e["ok"] for e in result["examples"])
            or (result.get("benchmark") is not None and not result["benchmark"].get("passed"))):
        return {"status": "skipped-baseline"}
    try:
        if mach is None:
            raise ValueError("deep trial requires a machine contract")
        home = os.environ["SOLOMON_HOME"]
        planner = load(os.path.join(home, "goetia", "deep_trial.py"), "deep_trial")
        report = planner.plan(getattr(machine_contract, "DEEP_MODEL", None),
                              normal_steps=mach.max_steps(machine_contract),
                              accepts=mach.deep_input_policy(machine_contract), **options)
    except Exception as e:
        return {"status": "invalid-model", "error": f"{type(e).__name__}: {e}"}
    if report["status"] != "planned":
        return report
    for probe in report["plans"]:
        inp = mach.as_input(probe["input"])
        out, crash = call(inp)
        for entry, rule in zip(result["rules"], rules):
            if not entry["ok"]:
                continue
            problem = crash
            try:
                bad = problem is not None or not rule["check"](copy.deepcopy(inp), copy.deepcopy(out))
            except Exception as e:
                problem, bad = f"Rule check raised {type(e).__name__}: {e}", True
            if bad:
                ce = {"input": inp, "got": repr(out), "crash": problem,
                      "shown": mach.show_ops(inp["init"], inp["ops"])}
                if problem is None:
                    ce["trace"] = mach.describe_trace(out)
                entry.update(ok=False, found_by="deep", counterexample=ce)
    report["status"] = "passed" if all(r["ok"] for r in result["rules"]) else "failed"
    return report


def main():
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    contract_path, cand_path, n = job["contract"], job["candidate"], int(job["trials"])
    import os
    # 抽出來的測試值不能跟著這個工具放在哪裡變：在任何抽樣之前先關掉 Hypothesis 的本地常數收集
    load(os.path.join(os.path.dirname(__file__), "sampling.py"), "sampling").pin()
    c = load(contract_path, "sealed_contract")
    archive = load(os.path.join(os.path.dirname(__file__), "replay.py"), "replay")
    destination = job.get("report")
    result = {"examples": [], "rules": [], "loaded": True}

    def publish():
        text = archive.report(result, mach is not None)
        if destination:
            archive.publish(Path(destination), text)
        else:
            print(text)

    if getattr(c, "REPLAY_IGNORE_KEY_ORDER", False) is True:
        result["ignore_key_order"] = True
    pending = []
    shrink_replay = getattr(c, "SHRINK_REPLAY", False) is True
    try:
        if cand_path.endswith(".wasm"):
            # Rust 工匠：模組在三角陣（沒有外部匯入的 WebAssembly）裡跑，這裡拿到的是陣外的傳話函式
            import ast
            import os
            sig = ast.parse(c.SIGNATURE + ": pass").body[0]
            params = [a.arg for a in sig.args.args]
            tri = load(os.path.join(os.environ["SOLOMON_HOME"], "goetia", "triangle.py"), "triangle")
            fn = tri.summon(cand_path, params)
        elif getattr(c, "KIND", None) == "machine":
            # 有狀態的契約：工匠交一組函式，包成「輸入一串操作、輸出整條軌跡」的單一函式來審
            import os
            home = os.environ["SOLOMON_HOME"]
            global mach
            mach = load(os.path.join(home, "goetia", "machine.py"), "machine")
            conj = load(os.path.join(home, "goetia", "conjuration.py"), "conjuration")
            cand = load(cand_path, "candidate")
            missing = [n for n in mach.function_names(c) if not callable(getattr(cand, n, None))]
            if missing:
                raise AttributeError(f"Missing required function(s): {', '.join(missing)}")
            global machine_contract
            machine_contract = c
            c = mach.Reduced(c, conj._type_check, {n: getattr(cand, n) for n in mach.function_names(c)})
            fn = c.call
        else:
            cand = load(cand_path, "candidate")
            fn = getattr(cand, c.NAME)
    except Exception as e:
        result["loaded"] = False
        import traceback
        result["load_error"] = f"{type(e).__name__}: {e}"
        result["traceback"] = traceback.format_exc()[-1500:]
        publish()
        return

    def call(inp):
        try:
            return fn(**copy.deepcopy(inp)), None
        except Exception as e:
            if mach is not None and isinstance(e, mach.Broken):
                return None, MachineFailure(e, phase="call")
            return None, f"{type(e).__name__}: {e}"

    machine_mod = mach   # 只有有狀態的契約才會載入
    for inp, expected in c.EXAMPLES:
        out, crash = call(inp)
        entry = {"input": inp, "expected": repr(expected), "got": repr(out),
                 "crash": crash, "ok": crash is None and out == expected}
        if machine_mod is not None:
            entry["shown"] = machine_mod.show_ops(inp["init"], inp["ops"])
            if not entry["ok"] and crash is None:
                entry["difference"] = machine_mod.first_difference(expected, out)
        result["examples"].append(entry)

    from hypothesis import HealthCheck, given, settings, strategies as st

    # 反例存檔：先重跑以前抓到過的反例（MacIver 的建議），再做隨機轟炸
    def prepare(value):
        if machine_mod is not None:
            if not machine_mod.valid_input(machine_contract, value):
                raise ValueError("invalid machine input")
            return value
        if not isinstance(value, dict) and len(c.INPUTS) == 1:
            value = {next(iter(c.INPUTS)): value}
        if not isinstance(value, dict) or value.keys() != c.INPUTS.keys():
            raise ValueError("invalid function arguments")
        return value

    replay, errors = [], []
    rp = job.get("replay")
    if rp:
        try:
            _, replay, errors = archive.read(rp, prepare)
        except (OSError, ValueError, RecursionError) as exc:
            result["replay_error"] = type(exc).__name__
    result["skipped"] = len(errors)
    result["replay_errors"] = errors
    result["replayed"] = len(replay)

    rules = list(c.RULES)
    if getattr(c, "CONJURATION", False):
        # 固定咒文：每份契約都有的標準條款，由工具提供，不寫在契約裡
        import os
        conj = load(os.path.join(os.environ["SOLOMON_HOME"], "goetia", "conjuration.py"), "conjuration")
        rules += conj.rules_for(c, fn)

    for rule in rules:
        replay_hit = first_failure(rule, call, replay, pending if mach and shrink_replay else None)
        if replay_hit is not None:
            result["rules"].append({"id": rule["id"], "text": rule["text"], "trials": n, "ok": False,
                                    "found_by": "replay", "counterexample": replay_hit})
            continue
        @settings(max_examples=n, derandomize=True, database=None, deadline=None,
                  suppress_health_check=list(HealthCheck))
        @given(st.fixed_dictionaries(c.INPUTS))
        def trial(inp):
            out, crash = call(inp)
            if crash is not None:
                raise Broken(inp, None, crash)
            try:
                ok = rule["check"](copy.deepcopy(inp), copy.deepcopy(out))
            except Exception as e:
                raise Broken(inp, out, f"Rule check raised {type(e).__name__}: {e}")
            if not ok:
                raise Broken(inp, out)

        entry = {"id": rule["id"], "text": rule["text"], "trials": n, "ok": True}
        try:
            trial()
        except BaseException as e:
            err = e
            if isinstance(err, BaseExceptionGroup):
                err = err.exceptions[0]
            entry["ok"] = False
            if isinstance(err, Broken):
                entry["counterexample"] = {"input": err.inp, "got": repr(err.out), "crash": err.crash}
            else:
                entry["counterexample"] = {"input": None, "got": None,
                                           "crash": f"{type(err).__name__}: {err}"}
        result["rules"].append(entry)

    # 函式契約的出題器（檔名由工作單的 generator 指定）：隨機測試之後，再用邊界導向的題目補試一輪。
    # 輸入長什麼樣子只由契約決定；讀不出來就不出題，並把原因寫進結果，不默默跳過。
    hunters = job.get("hunters")
    if hunters and machine_mod is None:
        shapes = load(os.path.join(os.path.dirname(__file__), "input_schema.py"), "input_schema")
        try:
            schema, valid = shapes.for_contract(c)
        except shapes.NotDerivable as why:
            result["generator"] = {"skipped": str(why)}
        else:
            gen = load(job["generator"], "vassago_current").generate_inputs
            extra = [i for i in gen(copy.deepcopy(schema), n * len(rules), 0) if valid(i)]
            result["generator"] = {"inputs": len(extra)}
            for entry, rule in zip(result["rules"], rules):
                if entry["ok"]:
                    hit = first_failure(rule, call, extra)
                    if hit:
                        entry.update(ok=False, found_by="v2", counterexample=hit)
    if machine_mod is not None and hunters:
        # 有狀態的契約：隨機測試之後，再補跑現行出題器排的操作
        try:
            extra = machine_plans(job.get("machine_generator"), n)
        except Exception:
            extra = []
        result["machine_plans"] = len(extra)
        for entry, rule in zip(result["rules"], rules):
            if entry["ok"]:
                hit = first_failure(rule, call, extra, pending)
                if hit:
                    entry.update(ok=False, found_by="v2", counterexample=hit)
    if machine_mod is not None:
        # 有狀態的契約：反例改寫成人看得懂的操作順序和每一步的結果
        for entry in result["rules"]:
            ce = entry.get("counterexample") or {}
            if ce.get("input") is None:
                continue
            ce["shown"] = machine_mod.show_ops(ce["input"]["init"], ce["input"]["ops"])
            if not ce.get("crash") and "trace" not in ce:
                try:
                    ce["trace"] = machine_mod.describe_trace(fn(**copy.deepcopy(ce["input"])))
                except Exception:
                    pass
    bench = getattr(c, "BENCHMARK", None)
    if bench is not None:
        try:
            result["benchmark"] = bench(fn)
        except Exception as e:
            result["benchmark"] = {"passed": False, "reasons": [f"Benchmark raised{type(e).__name__}: {e}"]}
    if job.get("deep") is not None:
        result["deep"] = run_deep(job["deep"], result, rules, call)

    # Publish the complete verdict before optional probes. Only another
    # complete verdict can replace it, regardless of candidate stdout.
    if pending and destination:
        publish()
        for ce, rule in pending:
            best = shrink_ops(rule, call, ce)
            if best is not ce:
                ce.update(best)
    publish()


if __name__ == "__main__":
    main()

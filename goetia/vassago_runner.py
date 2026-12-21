"""瓦沙克的實地試煉。這支檔案在獨立的子程序裡跑，結果用 JSON 印到標準輸出。

用法：python3 -I vassago_runner.py <契約.py> <實作.py> <每條規則的轟炸次數>
"""
import copy
import importlib.util
import json
import sys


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


def machine_plans(hunters, n):
    """有狀態契約：現行出題器（hunters/vassago_machine_v2.py）從契約素材排出 n 串操作。
    指令名稱先換成代號再交給它，排出來的值必須原封不動取自素材，不合格的整串丟掉。"""
    import os
    f = os.path.join(hunters, "vassago_machine_v2.py")
    if not os.path.exists(f):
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


def shrink_ops(rule, call, inp, out, crash):
    """出題器排的操作常常很長：一次拿掉一步，還是會違規就留著拿掉的版本，直到拿不動為止。"""
    def fails(cand):
        o, c = call(cand)
        if c is not None:
            return True, o, c
        try:
            return not rule["check"](copy.deepcopy(cand), copy.deepcopy(o)), o, None
        except Exception as e:
            return True, o, f"Rule check raised {type(e).__name__}: {e}"
    changed = True
    while changed:
        changed = False
        for k in range(len(inp["ops"]) - 1, -1, -1):
            cand = {"init": inp["init"], "ops": inp["ops"][:k] + inp["ops"][k + 1:]}
            bad, o, c = fails(cand)
            if bad:
                inp, out, crash, changed = cand, o, c, True
    return inp, out, crash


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
    contract_path, cand_path, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
    c = load(contract_path, "sealed_contract")
    result = {"examples": [], "rules": [], "loaded": True}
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
        print(json.dumps(result, ensure_ascii=False))
        return

    def call(inp):
        try:
            return fn(**copy.deepcopy(inp)), None
        except Exception as e:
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
    import ast
    import os
    replay = []
    rp = os.environ.get("SOLOMON_REPLAY")
    if rp and os.path.exists(rp):
        try:
            replay = [ast.literal_eval(x) for x in json.load(open(rp, encoding="utf-8")).get("inputs", [])]
        except Exception:
            replay = []
    if machine_mod is not None:
        replay = machine_mod.filter_finite_inputs(machine_contract, replay)
    result["replayed"] = len(replay)

    rules = list(c.RULES)
    if getattr(c, "CONJURATION", False):
        # 固定咒文：每份契約都有的標準條款，由工具提供，不寫在契約裡
        import os
        conj = load(os.path.join(os.environ["SOLOMON_HOME"], "goetia", "conjuration.py"), "conjuration")
        rules += conj.rules_for(c, fn)

    for rule in rules:
        replay_hit = None
        for inp in replay:
            out, crash = call(inp)
            bad = crash is not None
            if not bad:
                try:
                    bad = not rule["check"](copy.deepcopy(inp), copy.deepcopy(out))
                except Exception as e:
                    crash, bad = f"Rule check raised {type(e).__name__}: {e}", True
            if bad:
                replay_hit = {"input": inp, "got": repr(out), "crash": crash}
                break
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

    # 新瓦沙克（現行出題器 hunters/vassago_v4.py）：舊的轟炸之後，再用邊界導向的題目補試一輪
    hunters = sys.argv[4] if len(sys.argv) > 4 else None
    schema = getattr(c, "INPUT_SCHEMA", None)
    valid = getattr(c, "INPUT_VALID", lambda i: True)
    if hunters and schema is None:
        try:
            schema, v2 = load(f"{hunters}/schemas.py", "hunter_schemas").lookup(c.NAME)
            valid = v2 or valid
        except Exception:
            schema = None
    if hunters and schema is not None:
        gen = load(f"{hunters}/vassago_v4.py", "vassago_current").generate_inputs
        extra = [i for i in gen(copy.deepcopy(schema), n * len(rules), 0) if valid(i)]
        result["v2_inputs"] = len(extra)
        for entry, rule in zip(result["rules"], rules):
            if not entry["ok"]:
                continue
            for inp in extra:
                out, crash = call(inp)
                bad = crash is not None
                if not bad:
                    try:
                        bad = not rule["check"](copy.deepcopy(inp), copy.deepcopy(out))
                    except Exception as e:
                        crash, bad = f"Rule check raised {type(e).__name__}: {e}", True
                if bad:
                    entry["ok"] = False
                    entry["found_by"] = "v2"
                    entry["counterexample"] = {"input": inp, "got": repr(out), "crash": crash}
                    break
    if machine_mod is not None and hunters:
        # 有狀態的契約：隨機測試之後，再補跑現行出題器排的操作
        try:
            extra = machine_plans(hunters, n)
        except Exception:
            extra = []
        result["machine_plans"] = len(extra)
        for entry, rule in zip(result["rules"], rules):
            if not entry["ok"]:
                continue
            for inp in extra:
                out, crash = call(inp)
                bad = crash is not None
                if not bad:
                    try:
                        bad = not rule["check"](copy.deepcopy(inp), copy.deepcopy(out))
                    except Exception as e:
                        crash, bad = f"Rule check raised {type(e).__name__}: {e}", True
                if bad:
                    inp, out, crash = shrink_ops(rule, call, inp, out, crash)
                    entry["ok"] = False
                    entry["found_by"] = "v2"
                    entry["counterexample"] = {"input": inp, "got": repr(out), "crash": crash}
                    break
    if machine_mod is not None:
        # 有狀態的契約：反例改寫成人看得懂的操作順序和每一步的結果
        for entry in result["rules"]:
            ce = entry.get("counterexample") or {}
            if ce.get("input") is None:
                continue
            ce["shown"] = machine_mod.show_ops(ce["input"]["init"], ce["input"]["ops"])
            if not ce.get("crash"):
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
    if os.environ.get("SOLOMON_DEEP_TRIAL"):
        result["deep"] = run_deep(json.loads(os.environ["SOLOMON_DEEP_TRIAL"]), result, rules, call)
    print(json.dumps(result, ensure_ascii=False, default=repr))


if __name__ == "__main__":
    main()

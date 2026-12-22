"""召喚儀式：工匠寫 → 防作弊 → 轟炸 → 裁決 → 失敗就帶著反例重寫 → 通過後精煉。"""
import datetime
import json
import shutil
import subprocess
from pathlib import Path

from . import contract, crocell, machine, malphas, marbas, orobas, vassago, verification, zagan


def _candidate_result(sealed, code, cand_path, trials, *, lang):
    replay = sealed.path.with_name("counterexamples.json")
    if lang == "rust":
        # Keep failed Rust submissions as attempt artifacts, as before.
        cand_path.write_text(code, encoding="utf-8")
    result = verification.evaluate(sealed, code, trials, lang=lang, replay_file=replay)
    if lang == "python" and result.trial is not None:
        cand_path.write_text(code, encoding="utf-8")
    if result.wasm is not None:
        cand_path.with_suffix(".wasm").write_bytes(result.wasm)
    trial = result.trial
    if trial is not None and (lang == "python" or result.wasm is not None):
        trial = {**trial, "archived": vassago.archive_counterexamples(trial, replay)}
    return result.seal_problems, result.scan_problems, trial, result.verdict


def _examine(sealed, mod, code, cand_path, trials):
    return _candidate_result(sealed, code, cand_path, trials, lang="python")


def _examine_rust(sealed, mod, code, cand_path, trials):
    return _candidate_result(sealed, code, cand_path, trials, lang="rust")


def _gate_score(trial):
    """題庫分數裡公開那部分的總和（不算保留題），用來比改良版有沒有贏過底稿。
    題庫的分數不是 {名稱: [得分, 總分]} 這種形狀時回傳 None，就不比。"""
    bench = (trial or {}).get("benchmark") or {}
    gate = bench.get("gate")
    if isinstance(gate, (list, tuple)) and len(gate) == 2 and isinstance(gate[0], int):
        return gate[0]   # 題庫直接給「公開題 [得分, 總分]」時用這個
    score = bench.get("score")
    if not isinstance(score, dict) or not score:
        return None
    if not all(isinstance(v, (list, tuple)) and len(v) == 2 for v in score.values()):
        return None
    return sum(v[0] for k, v in score.items() if "heldout" not in k)


def _miss(label, name, case):
    """一道漏掉的公開題。題庫契約若替這題寫了 about（跟契約一起封印的說明），就原樣附上：
    工匠能多知道什麼由封印的契約決定，工具只轉達。"""
    about = case.get("about")
    return f"{label}：{name}（{about}）" if isinstance(about, str) and about else f"{label}：{name}"


def _public_misses(mod, trial):
    """公開題上漏掉了哪些（保留題不透露給工匠，它們的 about 也不轉達）。狀態機題庫用克羅賽量；
    其他題庫若在 details 裡標了 group 和 found，就列出公開組裡 found 為 False 的題目名稱。"""
    b = (trial or {}).get("benchmark") or {}
    details = b.get("details")
    if isinstance(details, dict) and details and all(
            isinstance(v, dict) and "group" in v and "found" in v for v in details.values()):
        return [_miss("沒揭穿", name, v) for name, v in sorted(details.items())
                if v["group"] == "gate" and not v["found"]]
    if isinstance(details, dict) and details and all(
            isinstance(v, dict) and "kind" in v and "smaller" in v for v in details.values()):
        # 扎岡那種題庫：公開的「可縮短」題裡，哪幾段沒縮短
        return [_miss("沒縮短", name, v) for name, v in sorted(details.items())
                if v["kind"] == "shrink" and not v["smaller"]]
    if isinstance(details, dict) and details and all(
            isinstance(v, dict) and "kind" in v and "caught" in v for v in details.values()):
        # 瓦沙克那種題庫：公開的錯誤版本裡，哪幾個沒揭穿（保留題不列）
        return [_miss("沒揭穿", name, v) for name, v in sorted(details.items())
                if v["kind"] == "wrong" and not v["caught"]]
    bench, width = getattr(mod, "BENCH", None), getattr(mod, "WIDTH", None)
    if bench is None or width is None or not b.get("details") or not (bench / "tasks.json").exists():
        return []
    data = json.loads((bench / "tasks.json").read_text(encoding="utf-8"))
    rows = [r for r in crocell.label(data, b["details"], width) if "heldout" not in r["group"]]
    return crocell.lines(rows, width) if rows else []


def _say_verdict(mod, seal_p, scan_p, trial, verdict):
    if seal_p or scan_p:
        print(f"  Candidate rejected by static checks:")
        for p in seal_p + scan_p:
            print(f"     · {p}")
        print("     Tests were not run for this candidate.")
    elif trial is not None and trial.get("loaded"):
        if trial.get("replayed"):
            print(f"  Replaying {trial['replayed']} saved counterexample(s)")
        ex_ok = sum(e["ok"] for e in trial["examples"])
        print(f"  Examples passed: {ex_ok}/{len(trial['examples'])}; "
              f"generated inputs per rule: {trial['rules'][0]['trials'] if trial['rules'] else 0}")
        generator = trial.get("generator") or {}
        if "inputs" in generator:
            print(f"  Boundary inputs from the generator: {generator['inputs']}")
        elif "skipped" in generator:
            print(f"  Input generator not used: {generator['skipped']}. "
                  "Declare INPUT_SCHEMA in the contract to use it.")
        for r in trial["rules"]:
            if r["ok"]:
                print(f"     ✓ {r['id']} {r['text']}")
            else:
                ce = r["counterexample"]
                src = {"replay": " (replay)", "v2": " (generated)"}.get(r.get("found_by"), "")
                if ce.get("shown"):
                    what = f"raised {ce['crash']}" if ce["crash"] else ce.get("trace", ce["got"])
                    print(f"     ✗ {r['id']} {r['text']}\n        Counterexample{src}: {ce['shown']}\n        Observed: {what}")
                    continue
                what = f"raised {ce['crash']}" if ce["crash"] else f"returned {ce['got']}"
                print(f"     ✗ {r['id']} {r['text']}　Counterexample{src}: {ce['input']} → {what}")
    b = (trial or {}).get("benchmark")
    if b is not None:
        print(f"  Benchmark: {b.get('summary', '')}")
        measured = crocell.for_benchmark(mod, b)
        if measured and len(measured) > 1:
            print(f"  Missed benchmark faults:")
            for line in measured:
                print(f"     · {line}")
    print(f"  Verdict: {'passed' if verdict['passed'] else 'failed'}")


_rel = contract.relative


def _pick_past(failed, keep=2):
    """挑最近幾個「失敗原因彼此不同」的版本，給工匠比對。"""
    picked, seen = [], []
    for item in reversed(failed):
        key = sorted(item["reasons"])
        if key in seen:
            continue
        seen.append(key)
        picked.append(item)
        if len(picked) == keep:
            break
    return list(reversed(picked))


def _load_past(run_dir):
    """讀上一次召喚的紀錄，取出沒通過的版本與原因（同一份封印契約判的）。"""
    run_dir = Path(run_dir)
    log = json.loads((run_dir / "log.json").read_text(encoding="utf-8"))
    return [{"code": (run_dir / a["file"]).read_text(encoding="utf-8"), "reasons": a["verdict"]["reasons"]}
            for a in log["attempts"] if not a["verdict"]["passed"]]


def summon(contract_path, medium, max_attempts=5, trials=vassago.DEFAULT_TRIALS, out_root=None, base=None, past_run=None,
           lang="python"):
    try:
        sealed = contract.open_sealed(contract_path)
    except contract.NotSealed as problem:
        print(f"Contract rejected: {problem}")
        return None
    contract_path, mod = sealed.path, sealed.module
    if lang == "rust" and machine.is_machine(mod):
        print(f"Stateful contracts currently require Python candidates.")
        return None
    view = contract.public_view(mod)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = Path(out_root or contract_path.parent / "runs") / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    log = {"contract": _rel(contract_path), "medium": medium.label, "attempts": [], "shrink": None, "refine": None,
           "lang": lang}
    rust = lang == "rust"
    if rust and not malphas.available():
        print(f"Rust builds require rustc, its wasm32-unknown-unknown target, and Python wasmtime.")
        return None

    print(f"\nGenerating candidates. Source: {medium.label}")
    print(f"Contract seal verified. Fingerprint: {sealed.seal['sha256'][:16]}…")

    log["base"] = None
    base_score, first_note = None, None
    if base:
        # 改良模式：先用同一份契約量底稿，報告裡並列，改良版比底稿差一眼看得出來
        base_src = Path(base).read_text(encoding="utf-8")
        print(f"\nBaseline candidate: {_rel(base)}")
        ext = ".rs" if rust else ".py"
        examine = _examine_rust if rust else _examine
        b_seal, b_scan, b_trial, b_verdict = examine(sealed, mod, base_src, run_dir / f"base{ext}", trials)
        _say_verdict(mod, b_seal, b_scan, b_trial, b_verdict)
        log["base"] = {"file": _rel(base), "verdict": b_verdict,
                       "benchmark": ((b_trial or {}).get("benchmark") or {}).get("summary")}
        if b_verdict["passed"]:
            base_score = _gate_score(b_trial)
            if base_score is not None:
                print(f"  The candidate must beat the baseline public benchmark score of {base_score}.")
        misses = _public_misses(mod, b_trial)
        if misses:
            # 現行版本在公開題上漏掉哪些，第一次就讓工匠知道（保留題不透露）
            first_note = ("現行版本在公開題上沒做到的地方：\n" + "\n".join(f"- {m}" for m in misses))

    feedback, final_code, history = None, None, []
    if first_note:
        feedback = first_note
    failed = _load_past(past_run) if past_run else []
    if failed:
        print(f"  Using {len(failed)} failed candidate(s) from a previous run as context.")
    for n in range(1, max_attempts + 1):
        print(f"\nAttempt {n}: candidate received")
        base_code = Path(base).read_text(encoding="utf-8") if base else None
        past = _pick_past(failed)
        if rust:
            code = marbas.extract_rust(medium.write(marbas.build_prompt_rust(view, feedback, base_code, past)))
            cand = run_dir / f"attempt_{n}.rs"
            seal_p, scan_p, trial, verdict = _examine_rust(sealed, mod, code, cand, trials)
        else:
            code = marbas.extract_code(medium.write(marbas.build_prompt(view, feedback, base_code, past,
                                                                        machine.is_machine(mod))))
            cand = run_dir / f"attempt_{n}.py"
            cand.write_text(code, encoding="utf-8")
            seal_p, scan_p, trial, verdict = _examine(sealed, mod, code, cand, trials)
        _say_verdict(mod, seal_p, scan_p, trial, verdict)
        if verdict["passed"] and base_score is not None:
            mine = _gate_score(trial)
            if mine is not None and mine <= base_score:
                # 改良模式：過了門檻但沒有贏過底稿，換上也沒有用，當作沒通過
                verdict = {"passed": False, "reasons": [
                    f"Public benchmark score {mine} did not beat the baseline score {base_score}"]}
                print(f"  Candidate rejected: score {mine} did not beat the baseline of {base_score}.")
        log["attempts"].append({"n": n, "file": cand.name, "verdict": verdict, "trial": trial})
        if verdict["passed"]:
            final_code = code
            break
        failed.append({"code": code, "reasons": verdict["reasons"]})
        for r in verdict["reasons"]:
            if r not in history:
                history.append(r)
        feedback = orobas.feedback_text(verdict)
        misses = _public_misses(mod, trial)
        if misses:
            feedback += ("\n\n克羅賽量出這一版在公開題上漏掉的錯（「太深」表示最短也要走到接近每條題目的長度才看得出來，"
                         "「不穩」表示換個種子就會漏）：\n" + "\n".join(f"- {m}" for m in misses))
        older = [r for r in history if r not in verdict["reasons"]]
        if older:
            feedback += "\n\n更早幾次也被擋過的原因（別再犯）：\n" + "\n".join(f"- {r}" for r in older)

    if final_code is None:
        print(f"\nNo candidate passed after {max_attempts} attempt(s). No final implementation was saved.")
    else:
        final_wasm = cand.with_suffix(".wasm") if rust else None
        _save_final(run_dir, final_code, final_wasm)
        _save_report(run_dir, mod, log, final_code)
        if not rust:
            shrunk = zagan.shrink(final_code)
            if shrunk != final_code:
                print(f"\nTrying a smaller candidate without an AI call.")
                s_seal, s_scan, s_trial, s_verdict = _examine(
                    sealed, mod, shrunk, run_dir / "shrunk.py", trials)
                _say_verdict(mod, s_seal, s_scan, s_trial, s_verdict)
                b0, b1 = zagan.size(final_code), zagan.size(shrunk)
                ok = s_verdict["passed"] and b1 < b0
                print(f"  Code size: {b0} → {b1} syntax nodes ({'accepted' if ok else 'kept original'})")
                log["shrink"] = {"file": "shrunk.py", "before": b0, "after": b1, "accepted": ok,
                                 "verdict": s_verdict, "trial": s_trial}
                if ok:
                    final_code = shrunk
                    _save_final(run_dir, final_code)
                    _save_report(run_dir, mod, log, final_code)

        build_prompt = marbas.build_refine_prompt_rust if rust else marbas.build_refine_prompt
        prompt = build_prompt(view, final_code)
        print(f"\nTrying to shorten the passing candidate.")
        try:
            refine = getattr(medium, "refine", None)
            answer = medium.write(prompt) if refine is None else refine(prompt, lang=lang)
        except (RuntimeError, OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
            # 精煉只是一個可選步驟。工匠失聯時，已通過的交付物還是有效。
            error = type(exc).__name__
            log["refine"] = {"accepted": False, "status": "unavailable", "error": error}
            print(f"  Refinement did not complete ({error}); kept the passing candidate.")
        else:
            extract = marbas.extract_rust if rust else marbas.extract_code
            size = zagan.rust_size if rust else zagan.size
            examine = _examine_rust if rust else _examine
            refined = extract(answer)
            before, after = size(final_code), size(refined)
            r_path = run_dir / ("refined.rs" if rust else "refined.py")
            r_seal, r_scan, r_trial, r_verdict = examine(sealed, mod, refined, r_path, trials)
            accepted = r_verdict["passed"] and after < before
            _say_verdict(mod, r_seal, r_scan, r_trial, r_verdict)
            unit = "tokens" if rust else "syntax nodes"
            print(f"  Code size: {before} → {after} {unit}; "
                  f"{'accepted refinement' if accepted else 'kept original'}")
            log["refine"] = {"file": r_path.name, "before": before, "after": after, "accepted": accepted,
                             "verdict": r_verdict, "trial": r_trial}
            if rust:
                log["refine"]["unit"] = "詞"
            if accepted:
                final_code = refined
                _save_final(run_dir, final_code, r_path.with_suffix(".wasm") if rust else None)

    _save_report(run_dir, mod, log, final_code)
    print(f"\nReport: {_rel(run_dir / 'report.md')}")
    return final_code


def _save_final(run_dir, code, wasm=None):
    if wasm is not None:
        shutil.copyfile(wasm, run_dir / "final.wasm")
    (run_dir / ("final.rs" if wasm is not None else "final.py")).write_text(code, encoding="utf-8")


def _save_report(run_dir, mod, log, final_code):
    (run_dir / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    (run_dir / "report.md").write_text(_report(mod, log, final_code, log["lang"]), encoding="utf-8")


def _report(mod, log, final_code, fence="python"):
    L = [f"# Candidate evaluation: {mod.NAME}", "", f"- Candidate source: {log['medium']}",
         f"- Attempts: {len(log['attempts'])}",
         f"- Result: {'passed' if final_code else 'failed'}", "", "## Contract rules", ""]
    L += [f"- {r['id']} {r['text']}" for r in mod.RULES]
    if log.get("base"):
        bs = log["base"]
        L += ["", "## Baseline candidate", "", f"- {bs['file']}: {'passed' if bs['verdict']['passed'] else 'failed'}"
              + (f"；{bs['benchmark']}" if bs.get("benchmark") else "")]
    L += ["", "## Attempts", ""]
    for a in log["attempts"]:
        L.append(f"### Attempt {a['n']}: {'passed' if a['verdict']['passed'] else 'failed'}")
        bench = (a.get("trial") or {}).get("benchmark") or {}
        if bench.get("summary"):
            L.append(f"- Benchmark: {bench['summary']}")
            measured = crocell.for_benchmark(mod, bench)
            if measured and len(measured) > 1:
                L.append("- Missed benchmark faults:")
                L += [f"  - {line}" for line in measured]
        L += [f"- {r}" for r in a["verdict"]["reasons"]] or ["- All checks passed"]
        L.append("")
    L += ["## Counterexamples", "", "These inputs exposed failures in earlier candidates:", ""]
    seen = set()
    for a in log["attempts"]:
        for r in (a["trial"] or {}).get("rules", []):
            if not r["ok"] and r["counterexample"]["input"] is not None:
                key = (r["id"], json.dumps(r["counterexample"]["input"], sort_keys=True))
                if key not in seen:
                    seen.add(key)
                    L.append(f"- {r['id']}: input {r['counterexample']['input']}")
    if not seen:
        L.append("- None")
    sh = log.get("shrink")
    if sh:
        b = (sh.get("trial") or {}).get("benchmark") or {}
        L += ["", "## Refinement without AI", "", f"- Size: {sh['before']} → {sh['after']} ({'accepted' if sh['accepted'] else 'kept original'})",
              f"- Recheck: {'passed' if sh['verdict']['passed'] else 'failed'}"
              + (f"；{b['summary']}" if b.get("summary") else "")]
        L += [f"  - {r}" for r in sh["verdict"]["reasons"]]
    if log["refine"]:
        rf = log["refine"]
        if rf.get("status") == "unavailable":
            L += ["", "## Refinement", "", f"- Refinement did not complete ({rf['error']}); kept the passing candidate."]
        else:
            L += ["", "## Refinement", "", f"- Size: {rf['before']} → {rf['after']} {('tokens' if rf.get('unit') else 'syntax nodes')}; "
                  f"{'accepted refinement' if rf['accepted'] else 'kept original'}"]
    if final_code:
        L += ["", "## Final candidate", "", f"```{fence}", final_code.rstrip(), "```"]
    return "\n".join(L) + "\n"

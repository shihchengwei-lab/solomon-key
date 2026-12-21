"""召喚儀式：工匠寫 → 防作弊 → 轟炸 → 裁決 → 失敗就帶著反例重寫 → 通過後精煉。"""
import datetime
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import andromalius, contract, crocell, machine, malphas, marbas, orobas, vassago, zagan
from .grimoire import tag


def _examine(contract_path, mod, code, cand_path, trials, *, deep=None, archive=True):
    seal_p = andromalius.check_seal(contract_path)
    trial_code = code
    if machine.is_framed(mod):
        # 框架契約：工匠只交小函式，要是純函式；試煉時接上契約附的框架
        scan_p = andromalius.scan_machine(code, machine.hook_names(mod)) + andromalius.scan_pure(code)
        trial_code = machine.compose(mod, code)
    elif machine.is_machine(mod):
        scan_p = andromalius.scan_machine(code, machine.function_names(mod))
    else:
        scan_p = andromalius.scan_code(code, mod.NAME)
    trial = None
    if not seal_p and not scan_p:
        cand_path.write_text(code, encoding="utf-8")
        # 試煉在本機暫存資料夾裡跑：契約複本＋實作複本。
        # 共用資料夾剛寫入的檔案可能要幾秒才看得到，而且複本跑完就丟，實作碰不到正本。
        with tempfile.TemporaryDirectory(prefix="vassago-") as tmp:
            c_copy = Path(tmp) / "sealed_contract.py"
            shutil.copyfile(contract_path, c_copy)
            if contract.fingerprint(c_copy) != contract.read_seal(contract_path)["sha256"]:
                seal_p = ["契約複本和封印指紋不符"]
            else:
                k_copy = Path(tmp) / "candidate.py"
                k_copy.write_text(trial_code, encoding="utf-8")
                replay = Path(contract_path).with_name("counterexamples.json")
                options = {"deep": deep} if deep is not None else {}
                trial = vassago.trial(c_copy, k_copy, trials, timeout=getattr(mod, 'TRIAL_TIMEOUT', 120),
                                      replay_file=replay, **options)
                if archive:
                    trial["archived"] = vassago.archive_counterexamples(trial, replay)
        seal_p = seal_p or andromalius.check_seal(contract_path)  # 跑完再驗一次封印
    return seal_p, scan_p, trial, orobas.judge(seal_p, scan_p, trial)


def deep_trial(contract_path, candidate_path, trials, max_steps, extra_ops):
    """Judge an existing Python candidate without changing the normal replay store."""
    from . import deep_trial as deep_mod
    deep_mod.bounds(max_steps, extra_ops)
    if trials < 1:
        raise ValueError("--trials must be positive")
    contract_path = Path(contract_path).resolve()
    seal_p = andromalius.check_seal(contract_path)
    if seal_p:
        return {"trial": None, "verdict": orobas.judge(seal_p, [], None), "exit_code": 1}
    mod = contract.load(contract_path)
    if not machine.is_machine(mod) or not hasattr(mod, "DEEP_MODEL"):
        raise ValueError("use a sealed Python machine contract with a DEEP_MODEL declaration")
    if max_steps <= machine.max_steps(mod):
        raise ValueError("deep --max-steps must exceed the contract's normal MAX_STEPS")
    candidate_path = Path(candidate_path)
    if candidate_path.suffix.lower() != ".py":
        raise ValueError("deep trial requires an existing Python candidate (.py)")
    code = candidate_path.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="solomon-deep-") as work:
        _, _, trial, verdict = _examine(contract_path, mod, code, Path(work) / "candidate.py",
                                       trials, deep={"max_steps": max_steps, "extra_ops": extra_ops},
                                       archive=False)
    status = ((trial or {}).get("deep") or {}).get("status")
    baseline_passed = verdict["passed"] if status != "failed" else True
    if verdict["passed"] and status != "passed":
        verdict = {"passed": False, "reasons": [f"Deep trial did not complete: {status or 'missing report'}"]}
        exit_code = 2
    else:
        exit_code = 0 if verdict["passed"] else 1
    return {"trial": trial, "verdict": verdict, "baseline_passed": baseline_passed, "exit_code": exit_code}


def _examine_rust(contract_path, mod, code, cand_path, trials):
    """Rust 工匠：安德雷斐斯先看原始碼，馬爾法斯編成 wasm，安德雷斐斯再驗編譯紀錄與匯入，瓦沙克在三角陣裡測。"""
    seal_p = andromalius.check_seal(contract_path)
    scan_p = andromalius.scan_rust(code)
    trial = None
    cand_path.write_text(code, encoding="utf-8")
    if not seal_p and not scan_p:
        with tempfile.TemporaryDirectory(prefix="vassago-") as tmp:
            built = malphas.build(code, Path(tmp) / "candidate.wasm")
            if not built["ok"]:
                trial = {"loaded": False, "load_error": "編譯失敗：" + " / ".join(built["errors"][:6]),
                         "examples": [], "rules": []}
            else:
                scan_p = andromalius.check_build(built)
                if not scan_p:
                    shutil.copyfile(built["wasm"], cand_path.with_suffix(".wasm"))
                    c_copy = Path(tmp) / "sealed_contract.py"
                    shutil.copyfile(contract_path, c_copy)
                    if contract.fingerprint(c_copy) != contract.read_seal(contract_path)["sha256"]:
                        seal_p = ["契約複本和封印指紋不符"]
                    else:
                        replay = Path(contract_path).with_name("counterexamples.json")
                        trial = vassago.trial(c_copy, built["wasm"], trials,
                                              timeout=getattr(mod, "TRIAL_TIMEOUT", 120), replay_file=replay)
                        trial["archived"] = vassago.archive_counterexamples(trial, replay)
        seal_p = seal_p or andromalius.check_seal(contract_path)
    return seal_p, scan_p, trial, orobas.judge(seal_p, scan_p, trial)


_CURRENT_MOD = {}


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


def _public_misses(mod, trial):
    """公開題上漏掉了哪些（保留題不透露給工匠）。狀態機題庫用克羅賽量；
    其他題庫若在 details 裡標了 group 和 found，就列出公開組裡 found 為 False 的題目名稱。"""
    b = (trial or {}).get("benchmark") or {}
    details = b.get("details")
    if isinstance(details, dict) and details and all(
            isinstance(v, dict) and "group" in v and "found" in v for v in details.values()):
        return [f"沒揭穿：{name}" for name, v in sorted(details.items())
                if v["group"] == "gate" and not v["found"]]
    if isinstance(details, dict) and details and all(
            isinstance(v, dict) and "kind" in v and "smaller" in v for v in details.values()):
        # 扎岡那種題庫：公開的「可縮短」題裡，哪幾段沒縮短
        return [f"沒縮短：{name}" for name, v in sorted(details.items())
                if v["kind"] == "shrink" and not v["smaller"]]
    if isinstance(details, dict) and details and all(
            isinstance(v, dict) and "kind" in v and "caught" in v for v in details.values()):
        # 瓦沙克那種題庫：公開的錯誤版本裡，哪幾個沒揭穿（保留題不列）
        return [f"沒揭穿：{name}" for name, v in sorted(details.items())
                if v["kind"] == "wrong" and not v["caught"]]
    bench, width = getattr(mod, "BENCH", None), getattr(mod, "WIDTH", None)
    if bench is None or width is None or not b.get("details") or not (bench / "tasks.json").exists():
        return []
    data = json.loads((bench / "tasks.json").read_text(encoding="utf-8"))
    rows = [r for r in crocell.label(data, b["details"], width) if "heldout" not in r["group"]]
    return crocell.lines(rows, width) if rows else []


def _say_verdict(seal_p, scan_p, trial, verdict):
    if seal_p or scan_p:
        print(f"  {tag('andromalius')} 抓到了！")
        for p in seal_p + scan_p:
            print(f"     · {p}")
        print("     這一版不准進入試煉。")
    elif trial is not None and trial.get("loaded"):
        if trial.get("replayed"):
            print(f"  {tag('vassago')} 先重跑存檔裡的 {trial['replayed']} 組舊反例")
        ex_ok = sum(e["ok"] for e in trial["examples"])
        print(f"  {tag('vassago')} 範例 {ex_ok}/{len(trial['examples'])} 通過；"
              f"每條規則各轟炸 {trial['rules'][0]['trials'] if trial['rules'] else 0} 組隨機輸入")
        for r in trial["rules"]:
            if r["ok"]:
                print(f"     ✓ {r['id']} {r['text']}")
            else:
                ce = r["counterexample"]
                src = {"replay": "（存檔反例）", "v2": "（新瓦沙克）"}.get(r.get("found_by"), "")
                if ce.get("shown"):
                    what = f"出錯 {ce['crash']}" if ce["crash"] else ce.get("trace", ce["got"])
                    print(f"     ✗ {r['id']} {r['text']}\n        反例{src}：{ce['shown']}\n        結果：{what}")
                    continue
                what = f"出錯 {ce['crash']}" if ce["crash"] else f"回傳 {ce['got']}"
                print(f"     ✗ {r['id']} {r['text']}　反例{src}：{ce['input']} → {what}")
    b = (trial or {}).get("benchmark")
    if b is not None:
        print(f"  【題庫】{b.get('summary', '')}")
        measured = crocell.for_benchmark(_CURRENT_MOD.get("mod"), b) if _CURRENT_MOD.get("mod") else None
        if measured and len(measured) > 1:
            print(f"  {tag('crocell')} 漏掉的錯：")
            for line in measured:
                print(f"     · {line}")
    print(f"  {tag('orobas')} {'通過。' if verdict['passed'] else '不通過。'}")


def _rel(p):
    root = Path(__file__).resolve().parents[1]
    try:
        return str(Path(p).resolve().relative_to(root))
    except ValueError:
        return Path(p).name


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


def summon(contract_path, medium, max_attempts=5, trials=1000, out_root=None, base=None, past_run=None,
           lang="python"):
    contract_path = Path(contract_path).resolve()
    seal_p = andromalius.check_seal(contract_path)
    if seal_p:
        print(f"{tag('andromalius')} {seal_p[0]}")
        return None
    mod = contract.load(contract_path)
    _CURRENT_MOD["mod"] = mod
    if lang == "rust" and machine.is_machine(mod):
        print(f"{tag('malphas')} 有狀態的契約目前只收 Python 工匠，Rust 還不支援。")
        return None
    view = contract.public_view(mod)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = Path(out_root or contract_path.parent / "runs") / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    log = {"contract": _rel(contract_path), "medium": medium.label, "attempts": [], "shrink": None, "refine": None,
           "lang": lang}
    rust = lang == "rust"
    if rust and not malphas.available():
        print(f"{tag('malphas')} 這台機器沒有 rustc、wasm32-unknown-unknown 目標或 Python 的 wasmtime，蓋不了。")
        return None

    print(f"\n召喚開始。AI 來源：{medium.label}")
    print(f"{tag('andromalius')} 封印完好，契約指紋 {contract.fingerprint(contract_path)[:16]}…")

    log["base"] = None
    base_score, first_note = None, None
    if base:
        # 改良模式：先用同一份契約量底稿，報告裡並列，改良版比底稿差一眼看得出來
        base_src = Path(base).read_text(encoding="utf-8")
        print(f"\n底稿｜{_rel(base)}")
        ext = ".rs" if rust else ".py"
        examine = _examine_rust if rust else _examine
        b_seal, b_scan, b_trial, b_verdict = examine(contract_path, mod, base_src, run_dir / f"base{ext}", trials)
        _say_verdict(b_seal, b_scan, b_trial, b_verdict)
        log["base"] = {"file": _rel(base), "verdict": b_verdict,
                       "benchmark": ((b_trial or {}).get("benchmark") or {}).get("summary")}
        if b_verdict["passed"]:
            base_score = _gate_score(b_trial)
            if base_score is not None:
                print(f"  （改良版的公開題分數要高過 {base_score} 才算數）")
        misses = _public_misses(mod, b_trial)
        if misses:
            # 現行版本在公開題上漏掉哪些，第一次就讓工匠知道（保留題不透露）
            first_note = ("現行版本在公開題上沒做到的地方：\n" + "\n".join(f"- {m}" for m in misses))

    feedback, final_code, history = None, None, []
    if first_note:
        feedback = first_note
    failed = _load_past(past_run) if past_run else []
    if failed:
        print(f"  （帶入上一次召喚的 {len(failed)} 個失敗版本給工匠比對）")
    for n in range(1, max_attempts + 1):
        print(f"\n第 {n} 次｜{tag('marbas')} 交出實作")
        base_code = Path(base).read_text(encoding="utf-8") if base else None
        past = _pick_past(failed)
        if rust:
            code = marbas.extract_rust(medium.write(marbas.build_prompt_rust(view, feedback, base_code, past)))
            cand = run_dir / f"attempt_{n}.rs"
            seal_p, scan_p, trial, verdict = _examine_rust(contract_path, mod, code, cand, trials)
        else:
            code = marbas.extract_code(medium.write(marbas.build_prompt(view, feedback, base_code, past,
                                                                        machine.is_machine(mod))))
            cand = run_dir / f"attempt_{n}.py"
            cand.write_text(code, encoding="utf-8")
            seal_p, scan_p, trial, verdict = _examine(contract_path, mod, code, cand, trials)
        _say_verdict(seal_p, scan_p, trial, verdict)
        if verdict["passed"] and base_score is not None:
            mine = _gate_score(trial)
            if mine is not None and mine <= base_score:
                # 改良模式：過了門檻但沒有贏過底稿，換上也沒有用，當作沒通過
                verdict = {"passed": False, "reasons": [
                    f"題庫公開題的分數 {mine} 沒有比現行版本的 {base_score} 高；改良版要贏過現行版本才算數"]}
                print(f"  {tag('orobas')} 過了門檻，但沒有贏過底稿（{mine} 對 {base_score}），不算通過。")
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
        print(f"\n{tag('orobas')} 試了 {max_attempts} 次都沒通過。魔神留在陣裡，沒有東西放出來。")
    else:
        final_wasm = cand.with_suffix(".wasm") if rust else None
        _save_final(run_dir, final_code, final_wasm)
        _save_report(run_dir, mod, log, final_code)
        if not rust:
            shrunk = zagan.shrink(final_code)
            if shrunk != final_code:
                print(f"\n{tag('zagan')} 先用不用 AI 的精煉器刪掉保證安全的部分")
                s_seal, s_scan, s_trial, s_verdict = _examine(
                    contract_path, mod, shrunk, run_dir / "shrunk.py", trials)
                _say_verdict(s_seal, s_scan, s_trial, s_verdict)
                b0, b1 = zagan.size(final_code), zagan.size(shrunk)
                ok = s_verdict["passed"] and b1 < b0
                print(f"  程式碼大小 {b0} → {b1} 個語法節點，{'採用' if ok else '不採用'}")
                log["shrink"] = {"file": "shrunk.py", "before": b0, "after": b1, "accepted": ok,
                                 "verdict": s_verdict, "trial": s_trial}
                if ok:
                    final_code = shrunk
                    _save_final(run_dir, final_code)
                    _save_report(run_dir, mod, log, final_code)

        build_prompt = marbas.build_refine_prompt_rust if rust else marbas.build_refine_prompt
        prompt = build_prompt(view, final_code)
        print(f"\n{tag('zagan')} 試著把通過的版本精煉得更短")
        try:
            answer = medium.write(prompt)
        except (RuntimeError, OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
            # 精煉只是一個可選步驟。工匠失聯時，已通過的交付物還是有效。
            error = type(exc).__name__
            log["refine"] = {"accepted": False, "status": "unavailable", "error": error}
            print(f"  精煉未完成（{error}），保留已通過版本。")
        else:
            extract = marbas.extract_rust if rust else marbas.extract_code
            size = zagan.rust_size if rust else zagan.size
            examine = _examine_rust if rust else _examine
            refined = extract(answer)
            before, after = size(final_code), size(refined)
            r_path = run_dir / ("refined.rs" if rust else "refined.py")
            r_seal, r_scan, r_trial, r_verdict = examine(contract_path, mod, refined, r_path, trials)
            accepted = r_verdict["passed"] and after < before
            _say_verdict(r_seal, r_scan, r_trial, r_verdict)
            unit = "詞" if rust else "個語法節點"
            print(f"  程式碼大小 {before} → {after} {unit}，"
                  f"{'採用精煉版' if accepted else '保留原版'}")
            log["refine"] = {"file": r_path.name, "before": before, "after": after, "accepted": accepted,
                             "verdict": r_verdict, "trial": r_trial}
            if rust:
                log["refine"]["unit"] = "詞"
            if accepted:
                final_code = refined
                _save_final(run_dir, final_code, r_path.with_suffix(".wasm") if rust else None)

    _save_report(run_dir, mod, log, final_code)
    print(f"\n報告：{_rel(run_dir / 'report.md')}")
    return final_code


def _save_final(run_dir, code, wasm=None):
    if wasm is not None:
        shutil.copyfile(wasm, run_dir / "final.wasm")
    (run_dir / ("final.rs" if wasm is not None else "final.py")).write_text(code, encoding="utf-8")


def _save_report(run_dir, mod, log, final_code):
    (run_dir / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    (run_dir / "report.md").write_text(_report(mod, log, final_code, log["lang"]), encoding="utf-8")


def _report(mod, log, final_code, fence="python"):
    L = [f"# 召喚報告：{mod.NAME}", "", f"- AI 來源：{log['medium']}",
         f"- 嘗試次數：{len(log['attempts'])}",
         f"- 結果：{'通過' if final_code else '未通過'}", "", "## 契約規則", ""]
    L += [f"- {r['id']} {r['text']}" for r in mod.RULES]
    if log.get("base"):
        bs = log["base"]
        L += ["", "## 底稿（改良模式）", "", f"- {bs['file']}：{'通過' if bs['verdict']['passed'] else '不通過'}"
              + (f"；{bs['benchmark']}" if bs.get("benchmark") else "")]
    L += ["", "## 每次嘗試", ""]
    for a in log["attempts"]:
        L.append(f"### 第 {a['n']} 次：{'通過' if a['verdict']['passed'] else '不通過'}")
        bench = (a.get("trial") or {}).get("benchmark") or {}
        if bench.get("summary"):
            L.append(f"- 題庫：{bench['summary']}")
            measured = crocell.for_benchmark(mod, bench)
            if measured and len(measured) > 1:
                L.append("- 克羅賽的量尺（漏掉的錯）：")
                L += [f"  - {line}" for line in measured]
        L += [f"- {r}" for r in a["verdict"]["reasons"]] or ["- 全部通過"]
        L.append("")
    L += ["## 邊界漏洞報告", "", "工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：", ""]
    seen = set()
    for a in log["attempts"]:
        for r in (a["trial"] or {}).get("rules", []):
            if not r["ok"] and r["counterexample"]["input"] is not None:
                key = (r["id"], json.dumps(r["counterexample"]["input"], sort_keys=True))
                if key not in seen:
                    seen.add(key)
                    L.append(f"- {r['id']}：輸入 {r['counterexample']['input']}")
    if not seen:
        L.append("- 沒有")
    sh = log.get("shrink")
    if sh:
        b = (sh.get("trial") or {}).get("benchmark") or {}
        L += ["", "## 不用 AI 的精煉器", "", f"- 大小 {sh['before']} → {sh['after']}，{'採用' if sh['accepted'] else '不採用'}",
              f"- 重審：{'通過' if sh['verdict']['passed'] else '不通過'}"
              + (f"；{b['summary']}" if b.get("summary") else "")]
        L += [f"  - {r}" for r in sh["verdict"]["reasons"]]
    if log["refine"]:
        rf = log["refine"]
        if rf.get("status") == "unavailable":
            L += ["", "## 精煉", "", f"- 精煉未完成（{rf['error']}），保留已通過版本。"]
        else:
            L += ["", "## 精煉", "", f"- 大小 {rf['before']} → {rf['after']}{rf.get('unit', '')}，"
                  f"{'採用精煉版' if rf['accepted'] else '保留原版'}"]
    if final_code:
        L += ["", "## 最終程式碼", "", f"```{fence}", final_code.rstrip(), "```"]
    return "\n".join(L) + "\n"

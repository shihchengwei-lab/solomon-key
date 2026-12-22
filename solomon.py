#!/usr/bin/env python3
"""Solomon's Key: contract-first acceptance testing for AI-written Python."""
import argparse
import codecs
import io
import json
import os
import subprocess
import sys
import traceback

from goetia import contract, marbas, seal as seal_mod, summon as summon_mod, vassago
from goetia.grimoire import GRIMOIRE, tag


def _print_json(value, **options):
    # Let JSON escape Unicode before a legacy stream can insert \x or \U escapes.
    encoding = getattr(sys.stdout, "encoding", None)
    escape = encoding is not None and codecs.lookup(encoding).name != "utf-8"
    print(json.dumps(value, ensure_ascii=escape, **options))


def _fail(args, exc):
    """Report anything that is not a verdict in one line. The caller exits with 2."""
    if os.environ.get("SOLOMON_DEBUG"):
        traceback.print_exception(exc, file=sys.stderr)
    if isinstance(exc, (RuntimeError, subprocess.TimeoutExpired)):
        message = f"Candidate provider failed: {exc}"
    elif isinstance(exc, (OSError, ValueError)):
        message = str(exc)
    else:
        message = f"{type(exc).__name__}: {exc} (set SOLOMON_DEBUG=1 for the traceback)"
    if getattr(args, "json", False):
        _print_json({"exit_code": 2, "error": message})
    else:
        print(message, file=sys.stderr)


def main():
    """Exit 0 or 1 only for a completed judgment. Every other outcome exits 2."""
    # Pipes and files have a fixed wire encoding. Keep the terminal's codec
    # and escape unsupported characters so display cannot interrupt a trial.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding=None if stream.isatty() else "utf-8",
                               errors="backslashreplace")
    args, plan_parser = _arguments()
    try:
        code = _run(args, plan_parser)
    except Exception as exc:
        _fail(args, exc)
        code = 2
    if code is not None:
        sys.exit(code)


def _arguments():
    import goetia
    ap = argparse.ArgumentParser(description="Solomon's Key: contract-first acceptance testing.")
    ap.add_argument("--version", action="version", version=f"solomon-key {goetia.__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("grimoire", help="Read the project lore and roles.")
    a = sub.add_parser("audit", help="Check a contract for inconsistent examples and missing rules."); a.add_argument("contract")
    s = sub.add_parser("seal", help="Seal a reviewed contract before judging candidates."); s.add_argument("contract"); s.add_argument("--yes", action="store_true")
    s.add_argument("--sealed-by", default=seal_mod.DEFAULT_SEALED_BY)
    u = sub.add_parser("unseal", help="Reopen a sealed contract for editing."); u.add_argument("contract")
    d = sub.add_parser("interview", help="Draft a contract from a written requirement."); d.add_argument("request"); d.add_argument("--out", required=True)
    d.add_argument("--medium", default="inbox", choices=["scripted", "inbox", "claude-cli"])
    d.add_argument("--script"); d.add_argument("--inbox")
    d.add_argument("--model", help="Claude Code model (default: the model selected in Claude Code)")
    d.add_argument("--ai-timeout", type=int, default=600, help="Maximum seconds to wait for each Claude Code response")
    ch = sub.add_parser("choose", help="Answer the contract's clarification question (A or B)."); ch.add_argument("out"); ch.add_argument("pick")
    m = sub.add_parser("summon", help="Generate, test, and refine candidate implementations."); m.add_argument("contract")
    m.add_argument("--medium", default="scripted", choices=["scripted", "inbox", "claude-cli"])
    m.add_argument("--script"); m.add_argument("--inbox"); m.add_argument("--max-attempts", type=int, default=5)
    m.add_argument("--trials", type=int, default=vassago.DEFAULT_TRIALS)
    m.add_argument("--model", help="Claude Code model (default: the model selected in Claude Code)")
    m.add_argument("--ai-timeout", type=int, default=600, help="Maximum seconds to wait for each Claude Code response")
    m.add_argument("--base", help="Use an existing candidate as the baseline for improvement.")
    m.add_argument("--past", help="Use failed candidates from a previous run directory as context.")
    m.add_argument("--lang", default="python", choices=["python", "rust"],
                   help="Candidate language. Rust candidates are built as WebAssembly.")
    for name, help_text in (("judge", "Judge an existing Python candidate against a sealed contract"),
                            ("deep-trial", "Compatibility alias for judge --deep")):
        jt = sub.add_parser(name, help=help_text)
        jt.add_argument("contract")
        jt.add_argument("candidate", help="an existing Python implementation")
        jt.add_argument("--trials", type=int, default=vassago.DEFAULT_TRIALS, help="ordinary trials per rule")
        if name == "judge":
            jt.add_argument("--deep", action="store_true", help="run extra routes after an ordinary pass")
        jt.add_argument("--max-steps", type=int, help="upper bound on one supplemental route")
        jt.add_argument("--extra-ops", type=int, help="total declared operation budget for supplemental routes")
        jt.add_argument("--json", action="store_true", help="write structured report to stdout")
    me = sub.add_parser("measure", help="Measure the shortest known sequence exposing each benchmark fault.")
    me.add_argument("contract"); me.add_argument("--log", help="Compare misses in each attempt from a previous run's log.json.")
    me.add_argument("--current", action="store_true", help="Include sequences from the current planner.")
    b = sub.add_parser("plan", help="Generate test sequences from a finite-state transition table.")
    b.add_argument("table", help="JSON:{\"alphabet\": event names, \"model\": {\"start\", \"edges\", \"observe\"}}")
    b.add_argument("--seed", type=int, default=0)
    b.add_argument("--strategy", choices=("bathin", "furcas"), default="bathin",
                   help="furcas: preserve baseline transitions and add checks for unchanged fields.")
    return ap.parse_args(), b


def _run(args, b):
    """Return the judgment's exit code, or None for commands that only print."""
    if args.cmd in ("audit", "seal", "interview", "choose"):
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_AS, (4 * 1024 ** 3, 4 * 1024 ** 3))
        except (ImportError, ValueError):
            pass

    if args.cmd == "grimoire":
        for key, d in GRIMOIRE.items():
            print(f"{tag(key)}\n   傳說：{d['lore']}\n   職責：{d['role']}\n")
    elif args.cmd == "audit":
        mod = contract.load(args.contract)
        seal_mod.show(mod)
        return 0 if seal_mod.report_audit(mod) else 1
    elif args.cmd == "seal":
        return 0 if seal_mod.seal(args.contract, args.yes, args.sealed_by) else 1
    elif args.cmd == "unseal":
        seal_mod.unseal(args.contract)
    elif args.cmd == "measure":
        from goetia import crocell
        mod = contract.load(args.contract)
        bench = getattr(mod, "BENCH", None)
        if bench is None or not (bench / "tasks.json").exists():
            raise ValueError("這份契約的題庫不是狀態機題庫，克羅賽量不了。")
        data = json.loads((bench / "tasks.json").read_text(encoding="utf-8"))
        lengths = crocell.family_lengths(data)
        print(f"{tag('crocell')} 題庫裡 {len(lengths)} 種錯的最短揭露長度（題單每條 {mod.WIDTH} 步）：")
        hist = {}
        for n in lengths.values():
            hist[n] = hist.get(n, 0) + 1
        print("  " + "、".join(f"{n} 步 {c} 種" for n, c in sorted(hist.items())))
        for (g, k, f), n in sorted(lengths.items()):
            if n >= mod.WIDTH - 1:
                print(f"  最深：{g}/{k} 的「{f}」要 {n} 步")
        runs = []
        if args.current:
            from goetia import bathin
            runs.append((f"現在的巴欽（{'Rust' if bathin._rust_planner() else 'Python'}）",
                         mod.BENCHMARK(lambda task, seed: bathin.plan_task(task, seed))))
        if args.log:
            log = json.loads(open(args.log, encoding="utf-8").read())
            for a in log["attempts"]:
                b = (a.get("trial") or {}).get("benchmark")
                if b:
                    runs.append((f"第 {a['n']} 次嘗試", b))
        for name, b in runs:
            print(f"\n{name}：{b.get('summary', '')}")
            for line in crocell.lines(crocell.label(data, b.get("details", {}), mod.WIDTH), mod.WIDTH):
                print(f"  {line}")
    elif args.cmd == "choose":
        from goetia import dantalion
        return 0 if dantalion.choose(args.out, args.pick) else 1
    elif args.cmd == "interview":
        from goetia import dantalion
        medium = marbas.make_medium(args.medium, args.script, args.inbox, args.model, args.ai_timeout)
        return 0 if dantalion.interview(args.request, medium, args.out) else 1
    elif args.cmd == "plan":
        from goetia import bathin
        task = json.loads(open(args.table, encoding="utf-8").read())
        if args.strategy == "furcas":
            from goetia import furcas
            model = task["model"]
            if "." not in task["alphabet"]:
                task = {
                    **task,
                    "alphabet": "." + "".join(task["alphabet"]),
                    "model": {**model, "edges": {
                        state: {**row, ".": state} for state, row in model["edges"].items()
                    }},
                }
            elif any(row.get(".") != state for state, row in model["edges"].items()):
                b.error("弗卡斯的填充事件 '.' 必須在每個狀態保持原狀")
            deck = furcas.plan_task(task, args.seed)
            label = tag("furcas")
        else:
            model = task["model"]
            deck = bathin.plan(model["start"], task["alphabet"],
                               lambda s, e: model["edges"][s][e], args.seed)
            label = tag("bathin")
        print(f"{label} 題單（{len(deck)} 條，每條 {bathin.WIDTH} 步，用{bathin.used_engine()}）：")
        _print_json(deck, indent=1)
    elif args.cmd in ("judge", "deep-trial"):
        from goetia import deep_trial as deep_mod, judge_cli
        use_deep = args.cmd == "deep-trial" or args.deep
        if not use_deep and (args.max_steps is not None or args.extra_ops is not None):
            raise ValueError("--max-steps and --extra-ops require --deep")
        plan = None
        if use_deep:
            plan = {"max_steps": deep_mod.DEFAULT_DEPTH if args.max_steps is None else args.max_steps,
                    "extra_ops": deep_mod.DEFAULT_EXTRA_OPS if args.extra_ops is None else args.extra_ops}
        report = judge_cli.judge_file(args.contract, args.candidate, args.trials, deep=plan)
        if args.json:
            _print_json(report, default=repr)
        else:
            deep = (report["trial"] or {}).get("deep", {})
            if deep:
                print(f"Deep trial: {deep['status']} ({deep.get('extra_ops', 0)} extra operations)")
                for plan in deep.get("plans", []):
                    target = plan["target"]
                    print(f"  {target['command']} / {target['guard']} / {target['outcome']}: "
                          f"{target['minimum_steps']} steps to reach; {len(plan['input']['ops'])} planned")
                if deep["status"] == "budget-exhausted":
                    print(f"  Selected routes need at least {deep['minimum_selected_ops']} operations.")
                if deep.get("error"):
                    print(deep["error"], file=sys.stderr)
            elif not use_deep and report["verdict"]["passed"]:
                print("Judge: passed")
            for reason in report["verdict"]["reasons"]:
                print(reason, file=sys.stderr)
        return report["exit_code"]

    elif args.cmd == "summon":
        medium = marbas.make_medium(args.medium, args.script, args.inbox, args.model, args.ai_timeout)
        code = summon_mod.summon(args.contract, medium, args.max_attempts, args.trials, base=args.base,
                                  past_run=args.past, lang=args.lang)
        return 0 if code else 1


if __name__ == "__main__":
    main()

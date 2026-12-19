"""但他林 × Lamport × 瓦沙克：將待定規格變成可驗收的交接。"""
import argparse
import itertools
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from goetia import vassago
import ragnarok_lamport as lamport

TRIALS = 32


def label(policy):
    return f"{policy.window}/{policy.after_agree}"


def distinguishing_examples(selected):
    """Use the smallest suite among the pairwise shortest witness candidates."""
    rivals = [p for p in lamport.variants() if p != selected]
    probes = set()
    for rival in rivals:
        boundary = lamport.earliest_difference(selected, rival)
        if boundary is not None:
            probes.add(boundary["tosses"])
    probes = sorted(probes, key=lambda tosses: (len(tosses), tosses))
    full = {label(rival) for rival in rivals}
    by_probe = {probe: {label(rival) for rival in rivals
                        if selected.outcome(probe) != rival.outcome(probe)} for probe in probes}
    for n in range(1, len(probes) + 1):
        covers = [subset for subset in itertools.combinations(probes, n)
                  if set().union(*(by_probe[probe] for probe in subset)) == full]
        if covers:
            chosen = min(covers, key=lambda subset: (sum(map(len, subset)), subset))
            return [{"tosses": list(probe), "expected": selected.outcome(probe),
                     "rejects": sorted(by_probe[probe])} for probe in chosen]
    raise ValueError("有政策無法靠有限狀態模型區分")


def _candidate_source(policy):
    # The implementation consumes a prefix and searches it for adjacent
    # triples; it does not import or execute the referee's transition table.
    return f"""
WINDOW = {policy.window!r}
AFTER_AGREE = {policy.after_agree!r}

def read_divination(tosses):
    prefix = []
    used = 0
    for event in tosses:
        if used == 9:
            break
        prefix.append(event)
        used += WINDOW == 'all-tosses' or event != '笑筊'
    approve = next((i for i in range(2, len(prefix))
                    if prefix[i-2:i+1] == ['聖筊'] * 3), len(prefix))
    reject = prefix.index('陰筊') if '陰筊' in prefix else len(prefix)
    if reject < len(prefix) and (AFTER_AGREE == 'veto-in-window' or reject < approve):
        return '不同意'
    if approve < len(prefix):
        return '同意'
    return '未決定'
""".lstrip()


def _contract_source(selected, examples):
    table = lamport.table(selected)
    # This is a lab fixture passed into the real Vassago runner. It never becomes
    # a sealed project contract. Exact outputs are derived from the selected table.
    return f"""
from hypothesis import strategies as st
NAME = 'read_divination'
EVENTS = {lamport.EVENTS!r}
INPUTS = {{'tosses': st.lists(st.sampled_from(EVENTS), min_size=0, max_size=15)}}
TABLE = {table["states"]!r}

def expected(tosses):
    state = 0
    for toss in tosses:
        state = TABLE[state]['on'][toss]
    return TABLE[state]['verdict']

RULES = [{{'id': 'P1', 'text': '回傳值必須符合選定的有限狀態表',
          'check': lambda i, o: type(o) is str and o == expected(i['tosses'])}}]
EXAMPLES = {examples!r}
""".lstrip()


def _run_trials(selected, examples):
    results = []
    with TemporaryDirectory(prefix="valhalla-coop-") as temp:
        root = Path(temp)
        contract_path = root / "contract.py"
        contract_path.write_text(_contract_source(selected, examples), encoding="utf-8")
        for index, candidate in enumerate(lamport.variants()):
            path = root / f"candidate_{index}.py"
            source = _candidate_source(candidate)
            path.write_text(source, encoding="utf-8")
            trial = vassago.trial(contract_path, path, trials=TRIALS, timeout=15, use_v2=False)
            # A loader error or broken referee is not counted as a behavioral rejection.
            if (not trial.get("loaded") or len(trial.get("rules", ())) != 1
                    or len(trial.get("examples", ())) != len(examples)):
                raise RuntimeError(trial.get("load_error") or "試煉紀錄不完整")
            rule = trial["rules"][0]
            counter = rule.get("counterexample")
            if counter and (counter.get("input") is None or counter.get("crash")):
                raise RuntimeError(f"規則試煉未完成：{counter}")
            failed = [x for x in trial["examples"] if not x["ok"]]
            if any(x.get("crash") for x in failed):
                raise RuntimeError("示範實作未能執行，不能算作政策命中")
            results.append({"candidate": label(candidate), "passed": not failed and rule["ok"],
                            "property_passed": rule["ok"], "failed_examples": failed,
                            "property_counterexample": counter})
    return results


def _example_only(policy, examples):
    """Run the same prefix implementation without property trials for comparison."""
    env = {}
    exec(compile(_candidate_source(policy), "<bundled policy fixture>", "exec"), env)
    return all(env["read_divination"](**inp) == out for inp, out in examples)


def verify(selected):
    from examples.poe import contract as draft

    original_policy = lamport.Policy(*lamport.DEFAULT_DANTALION)
    # Refuse a silent handoff if archived examples no longer describe the
    # mapping documented in the earlier comparison.
    if any(original_policy.outcome(inp["tosses"]) != out for inp, out in draft.EXAMPLES):
        raise ValueError("但他林草稿範例已變更，需要重新對齊政策")
    old_examples = [(inp, selected.outcome(inp["tosses"])) for inp, _ in draft.EXAMPLES]
    changed = [{"tosses": inp["tosses"], "draft": before, "explicit_policy": after}
               for (inp, before), (_, after) in zip(draft.EXAMPLES, old_examples) if before != after]
    generated = distinguishing_examples(selected)
    new_examples = [({"tosses": p["tosses"]}, p["expected"]) for p in generated]
    examples = old_examples + [x for x in new_examples if x not in old_examples]
    rivals = [p for p in lamport.variants() if p != selected]
    old_missed = [label(p) for p in rivals if _example_only(p, old_examples)]
    target_missed = [label(p) for p in rivals if _example_only(p, new_examples)]
    trials = _run_trials(selected, examples)
    passed = [x["candidate"] for x in trials if x["passed"]]
    return {"format": "ragnarok-coop-1", "policy": label(selected),
            "draft_examples": len(old_examples), "changed_examples": changed,
            "added_examples": len(examples) - len(old_examples), "short_witnesses": generated,
            "targeted_examples": len(new_examples),
            "wrong_policies": len(rivals), "example_only_missed_before": old_missed,
            "targeted_example_only_missed": target_missed, "hypothesis_budget_per_candidate": TRIALS,
            "vassago": trials, "passed_candidates": passed,
            "verified": passed == [label(selected)] and not target_missed}


def demo():
    rows = [verify(policy) for policy in lamport.variants()]
    return {"format": "ragnarok-coop-demo-1", "scope": "policy sandbox, no actual policy chosen",
            "verified": all(row["verified"] for row in rows), "policies": rows,
            "total_wrong_policy_implementations": sum(row["wrong_policies"] for row in rows),
            "total_missed_by_examples_before": sum(len(row["example_only_missed_before"]) for row in rows),
            "total_missed_by_targeted_examples": sum(len(row["targeted_example_only_missed"]) for row in rows),
            "total_missed_by_hypothesis_only": sum(
                trial["property_passed"] for row in rows for trial in row["vassago"]
                if trial["candidate"] != row["policy"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("inspect", help="未明確指定政策時只列出待確認")
    trial = commands.add_parser("demo", help="回放四種假設組合，不替需求方定案")
    check = commands.add_parser("verify", help="用明確指定的政策做示範驗收")
    check.add_argument("--window", choices=lamport.WINDOWS, required=True)
    check.add_argument("--after-agree", choices=lamport.AFTER_AGREE, required=True)
    for sub in (check, trial):
        sub.add_argument("--out", type=Path, help="另存戰報，不覆寫")
    args = parser.parse_args()
    if args.command == "inspect":
        result = {"status": "awaiting_choices", "questions": lamport.questions()}
    elif args.command == "demo":
        result = demo()
    else:
        result = verify(lamport.Policy(args.window, args.after_agree))
    encoded = json.dumps(result, indent=2, ensure_ascii=False)
    if getattr(args, "out", None):
        with args.out.open("x", encoding="utf-8") as f:
            f.write(encoded + "\n")
    print(encoded)


if __name__ == "__main__":
    main()

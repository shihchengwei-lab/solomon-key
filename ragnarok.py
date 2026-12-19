"""瓦爾哈拉七席輪值：有限改進、保留舊命中，最後同場對戰。"""
import argparse
import copy
import json
from pathlib import Path

from goetia.hunters.vassago_v2 import generate_inputs as demon
import valhalla
import valhalla_learn as learn

# Lamport: fixed input budget, separate seeds, explicit stop.
SLOTS = (7, 15, 23, 29)
MAX_ROUNDS = 8
FINAL_SEEDS = (211, 487, 997, 1663)


def forge(plan):
    """Thompson: one learned relation occupies at most one existing draw."""
    incumbent = valhalla.make_generator(learn.INCUMBENT)

    def generate(schema, n, seed):
        rows = incumbent(schema, n, seed)
        # Slots are fixed absolute positions: the same edits also face the
        # original full-budget regression suite.
        if len(rows) < valhalla.BUDGET:
            return rows
        for rule, slot in plan:
            for probe in learn.relation_probes(schema, rows[0], rule):
                if probe not in rows:
                    rows[slot] = copy.deepcopy(probe)
                    break
        return rows

    return generate


def lost_hits(before, after):
    """Liskov: preserve individual old hits and reject false alarms separately."""
    if before.keys() != after.keys():
        raise ValueError("裁判題庫不一致")
    return sorted(key for key, (correct, at) in before.items()
                  if (correct and after[key][1] is not None)
                  or (not correct and at is not None and after[key][1] is None))


def training(cases, rounds, guard_suites):
    if not 1 <= rounds <= MAX_ROUNDS:
        raise ValueError(f"輪數必須在 1 到 {MAX_ROUNDS}")
    plan = ()
    initial = current = learn.score(cases, learn.TRAIN_SEEDS, generator=forge(plan))
    guards = [suite(forge(plan)) for suite in guard_suites]
    evidence, logs, oracle_inputs = {}, [], 0
    stop = "到達輪數上限"
    for index in range(1, rounds + 1):
        # Dijkstra and Hughes: find missed behavior, then infer reusable probes.
        for case in cases:
            missed = any(current[f"{case.name}@{seed}"][1] is None for seed in learn.TRAIN_SEEDS)
            if missed and case.name not in evidence:
                evidence[case.name], inspected = learn.mine(case)
                oracle_inputs += inspected
        rules = sorted(set().union(*(set(found) for found in evidence.values()))
                       - {rule for rule, _ in plan})
        free_slots = [slot for slot in SLOTS if slot not in {s for _, s in plan}]
        best = None
        attempted = rejected = 0
        for rule in rules:
            for slot in free_slots:
                candidate = plan + ((rule, slot),)
                generated = forge(candidate)
                result = learn.score(cases, learn.TRAIN_SEEDS, generator=generated)
                attempted += 1
                if not valhalla.wins(result, current):
                    continue
                checked = [suite(generated) for suite in guard_suites]
                if any(lost_hits(before, after) for before, after in zip(guards, checked)):
                    rejected += 1
                    continue
                # Beck: a tie does not earn more machinery; stable rule/slot
                # order is the tie-breaker among equally simple one-step edits.
                if best is None or valhalla.rank(result) > valhalla.rank(best[1]):
                    best = candidate, result, checked
        # Valkyrie: only an allowed, strictly better challenger inherits the seat.
        if best:
            plan, current, guards = best
        logs.append({"round": index, "attempted": attempted, "rejected_regression": rejected,
                     "promoted": best is not None, "plan": plan,
                     "training": learn.mutation_summary(current)})
        if best is None:
            stop = "沒有保住舊命中又能進步的候選"
            break
    return plan, {"rounds": logs, "stop": stop, "oracle_inputs": oracle_inputs,
                  "baseline": learn.mutation_summary(initial), "champion": learn.mutation_summary(current)}


def _guard_suites():
    from experiments.valhalla_transfer import holdout_cases
    previous = holdout_cases()  # last experiment is now development evidence
    return [
        lambda gen: valhalla.evaluate(learn.INCUMBENT, "train", generator=gen),
        lambda gen: valhalla.evaluate(learn.INCUMBENT, "holdout", generator=gen),
        lambda gen: learn.score(previous, learn.TRANSFER_SEEDS, generator=gen),
    ]


def _final():
    from experiments.ragnarok_final import final_cases
    return final_cases()


def campaign(rounds=MAX_ROUNDS, final_loader=_final, full_gate=None):
    plan, evidence = training(learn.training_cases(), rounds, _guard_suites())
    if full_gate is None:
        full_gate = lambda p: valhalla._regression(p, factory=forge, baseline=())
    full = full_gate(plan)
    entrant = plan if full["passed"] else ()
    cases = final_loader()  # exactly once; no feedback into this campaign
    teams = {"demon_vassago": demon, "first_einherjar": forge(()), "ragnarok_einherjar": forge(entrant)}
    outcomes = {key: learn.score(cases, FINAL_SEEDS, generator=gen) for key, gen in teams.items()}
    defender, champion = outcomes["demon_vassago"], outcomes["ragnarok_einherjar"]
    regression = lost_hits(defender, champion)
    improved = valhalla.wins(champion, defender) and not regression
    reversal = valhalla.wins(defender, champion)
    verdict = "einherjar_win" if improved else "vassago_win" if reversal else "no_clear_winner"
    result = {"scores": {key: learn.mutation_summary(data) for key, data in outcomes.items()},
              "lost_demon_hits": regression, "verdict": verdict,
              "new_hits_vs_demon": [key for key, (_, at) in champion.items()
                                    if at is not None and defender[key][1] is None],
              "new_hits_vs_first": [key for key, (_, at) in champion.items()
                                    if at is not None and outcomes["first_einherjar"][key][1] is None]}
    # Promotion for use after the one-shot evaluation must also preserve the
    # first champion's fresh hits; winning against the demon alone cannot do it.
    promote = bool(entrant) and valhalla.wins(champion, outcomes["first_einherjar"])
    return {"format": "ragnarok-1", "budget": valhalla.BUDGET,
            "training_seeds": learn.TRAIN_SEEDS, "final_seeds": FINAL_SEEDS,
            "evolution": evidence, "full_guard": full, "entrant": entrant,
            "ragnarok": result, "promoted": promote, "selected_plan": entrant if promote else ()}


def narration(report):
    e, r = report["evolution"], report["ragnarok"]
    rounds = e["rounds"]
    yield f"【Lamport／立約】每組 {report['budget']} 筆；不以決戰題調參。"
    yield f"【Dijkstra／挑錯】訓練查驗 {e['oracle_inputs']} 筆反例搜尋輸入。"
    for row in rounds:
        yield f"【Hughes／第 {row['round']} 輪】合成並試跑 {row['attempted']} 位挑戰者。"
        yield f"【Liskov／回歸】其中 {row['rejected_regression']} 位因漏掉舊命中被擋。"
        yield f"【Beck／取捨】{'留下最小的合格進步' if row['promoted'] else '不為平手加新策略'}。"
        yield f"【女武神／選席】{'本輪授位' if row['promoted'] else '停止升代'}。"
    yield f"【Thompson／出戰】凍結策略 {report['entrant']}；{e['stop']}。"
    yield "【Ragnarok／決戰】"
    for key, stats in r["scores"].items():
        yield f"  {key}: {stats['caught']}/{stats['total']}"
    verdicts = {"einherjar_win": "英靈勝", "vassago_win": "瓦沙克勝", "no_clear_winner": "無明確勝方"}
    yield f"  {verdicts[r['verdict']]}；{'女武神授位' if report['promoted'] else '沒有換代'}。"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, choices=range(1, MAX_ROUNDS + 1), default=MAX_ROUNDS)
    parser.add_argument("--out", type=Path, help="另存完整戰報，不覆寫")
    parser.add_argument("--json", action="store_true", help="以 JSON 取代 CLI 儀式")
    args = parser.parse_args()
    report = campaign(args.rounds)
    encoded = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(encoded + "\n")
    print(encoded if args.json else "\n".join(narration(report)))


if __name__ == "__main__":
    main()

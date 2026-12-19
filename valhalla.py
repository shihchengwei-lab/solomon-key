"""英靈殿工作台：演化一個會找重試與取消時序錯誤的出題器。"""
import argparse
from collections import deque
import itertools
import json
from pathlib import Path

from einherjar.retry_contract import Spec, State, TOKENS, TRAINING, observe, realize, step
from goetia.hunters.vassago_v3 import generate_inputs

SLOTS = 14
WIDTH = 12
ROUNDS = 5
PROPOSALS = 64
TRAIN_SPECS = (Spec(2, 3), Spec(4, 4))


def baseline():
    schema = {"fields": {"recipe": {"type": "str", "alphabet": TOKENS,
                                    "min_size": WIDTH, "max_size": WIDTH}}}
    return tuple(x["recipe"] for x in generate_inputs(schema, SLOTS, 0))


def difference(spec, fault, recipe):
    ref = alt = State()
    for i, token in enumerate(recipe):
        event, amount = realize(token, ref)
        ref = step(spec, ref, event, amount)
        alt = step(spec, alt, event, amount, fault)
        if observe(ref) != observe(alt):
            return {"prefix": recipe[:i + 1], "ref": observe(ref), "candidate": observe(alt)}
    return None


def shortest(spec, fault):
    queue = deque([(State(), State(), "")])
    seen = {(State(), State())}
    while queue:
        ref, alt, prefix = queue.popleft()
        if len(prefix) >= WIDTH:
            continue
        for token in TOKENS:
            event, amount = realize(token, ref)
            a, b = step(spec, ref, event, amount), step(spec, alt, event, amount, fault)
            trace = prefix + token
            if observe(a) != observe(b):
                return trace
            key = a, b
            if key not in seen:
                seen.add(key)
                queue.append((a, b, trace))
    return None


def table(specs, faults):
    return {(spec, fault): f"delay={spec.base_delay}/attempts={spec.max_attempts}/{fault}"
            for spec, fault in itertools.product(specs, faults)}


def hits(deck, cases):
    return {label for (spec, fault), label in cases.items()
            if any(difference(spec, fault, trace) for trace in deck)}


def _frozen_after_learning(start):
    cases = table(TRAIN_SPECS, TRAINING)
    before = known = hits(start, cases)
    current = start
    rounds = []
    cached = {}
    for turn in range(1, ROUNDS + 1):
        recipes = set()
        for (spec, fault), label in cases.items():
            if label in known:
                continue
            key = spec, fault
            if key not in cached:
                cached[key] = shortest(spec, fault)
            witness = cached[key]
            if witness:
                for suffix in ("", "Fbe", "Fbea", "XeKS", "XebS"):
                    if len(witness + suffix) <= WIDTH:
                        recipes.add((witness + suffix).ljust(WIDTH, "."))
        # Try high-coverage recipes before lower-coverage alternatives,
        # with the same deterministic cap in every round.
        recipes = sorted(recipes - set(current), key=lambda recipe: (
            -len(hits((recipe,), cases) - known), recipe))
        proposals = itertools.islice(((slot, recipe) for slot in range(SLOTS) for recipe in recipes), PROPOSALS)
        best, best_hits = current, known
        tested = 0
        for slot, recipe in proposals:
            trial = current[:slot] + (recipe,) + current[slot + 1:]
            found = hits(trial, cases)
            tested += 1
            if known <= found and len(found) > len(best_hits):
                best, best_hits = trial, found
        rounds.append({"round": turn, "tested": tested, "promoted": best != current,
                       "training_hits": len(best_hits)})
        if best == current:
            break
        current, known = best, best_hits
    return current, {"before": len(before), "after": len(known), "total": len(cases), "rounds": rounds}


def _reserved():
    from einherjar.retry_reserved import RESERVED_SPECS, RESERVED_FAULTS
    return RESERVED_SPECS, RESERVED_FAULTS


def campaign(load_reserved=_reserved):
    initial = baseline()
    contender, training = _frozen_after_learning(initial)
    specs, faults = load_reserved()
    if set(specs) & set(TRAIN_SPECS) or set(faults) & set(TRAINING):
        raise ValueError("保留設定或錯版與訓練重疊")
    cases = table(specs, faults)
    old, new = hits(initial, cases), hits(contender, cases)
    approved = old < new
    return {"format": "einherjar-retry-1", "traces": SLOTS, "events_per_trace": WIDTH,
            "training": training, "reserved": {"before": len(old), "after": len(new), "total": len(cases),
                                                "lost": sorted(old - new), "added": sorted(new - old)},
            "promoted": approved, "initial": initial, "contender": contender,
            "selected": contender if approved else initial,
            "ragnarok": "not-run: reserved for a matched main/Valhalla comparison"}


def materialize(deck, spec):
    """Export concrete input traces; the receiving implementation sees no oracle."""
    if len(deck) != SLOTS or any(not isinstance(t, str) or len(t) != WIDTH or set(t) - set(TOKENS) for t in deck):
        raise ValueError("題庫超出固定預算或格式不符")
    output = []
    for recipe in deck:
        events, state = [], State()
        for token in recipe:
            event, amount = realize(token, state)
            events.append({"event": event, "amount": amount})
            state = step(spec, state, event, amount)
        output.append(events)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    trial = commands.add_parser("trial", help="英靈在時序題上訓練、凍結、驗收")
    trial.add_argument("--out", type=Path)
    commands.add_parser("hall", help="列出英靈的工作流程")
    commands.add_parser("forge", help="讓出題策略換代，驗收跨工作流能力")
    commands.add_parser("deep-trial", help="驗收長序列候選能否取代現任")
    commands.add_parser("fork-trial", help="在同樣題數下比較長前綴的成對收尾")
    draw = commands.add_parser("draw", help="把驗收後的出題器轉成可供工匠使用的事件")
    draw.add_argument("report", type=Path)
    draw.add_argument("--delay", type=int, choices=range(1, 17), required=True)
    draw.add_argument("--attempts", type=int, choices=range(1, 7), required=True)
    args = parser.parse_args()
    if args.command == "hall":
        print("Lamport 定狀態與時計；Hughes 從失敗生成下一批事件；女武神以保留題決定授位。")
        return
    if args.command == "draw":
        report = json.loads(args.report.read_text(encoding="utf-8"))
        if report.get("format") != "einherjar-retry-1":
            parser.error("報告版本不符")
        deck = report["selected"] if report["promoted"] else report["initial"]
        print(json.dumps(materialize(deck, Spec(args.delay, args.attempts)), ensure_ascii=False))
        return
    if args.command == "fork-trial":
        from einherjar.fork_rehearsal import campaign as fork_campaign
        print(json.dumps(fork_campaign(), ensure_ascii=False, indent=2))
        return
    if args.command == "deep-trial":
        from einherjar.deep_rehearsal import campaign as deep_campaign
        print(json.dumps(deep_campaign(), ensure_ascii=False, indent=2))
        return
    if args.command == "forge":
        from einherjar.forge import campaign as forge_campaign
        print(json.dumps(forge_campaign(), ensure_ascii=False, indent=2))
        return
    result = json.dumps(campaign(), ensure_ascii=False, indent=2)
    if args.out:
        with args.out.open("x", encoding="utf-8") as file:
            file.write(result + "\n")
    print(result)


if __name__ == "__main__":
    main()

"""Two testing tools evolve against each other's synthetic wrong implementations."""
import argparse
from collections import deque
from dataclasses import dataclass, field
import json
from pathlib import Path

from experiments.lending_rules import EVENTS, ORACLE, START, TRAIN_EDGES, training_mutants
from goetia.hunters.vassago_v2 import generate_inputs

SLOTS = 8
WIDTH = 8
MAX_ROUNDS = 16


def pad(trace):
    if len(trace) > WIDTH or set(trace) - set(EVENTS):
        raise ValueError("事件序列超出競技契約")
    return trace + "N" * (WIDTH - len(trace))


def shortest(variant):
    """Shortest input that makes an observable state value disagree."""
    queue = deque([(START, "")])
    seen = {START}
    while queue:
        state, prefix = queue.popleft()
        if len(prefix) == WIDTH:
            continue
        for action in EVENTS:
            dst = ORACLE.step(state, action)
            trace = prefix + action
            if variant.step(state, action) != dst:
                return trace
            if dst not in seen:
                seen.add(dst)
                queue.append((dst, trace))
    return None


def failure(trace, variant):
    expected = actual = START
    for index, event in enumerate(trace):
        expected, actual = ORACLE.step(expected, event), variant.step(actual, event)
        if expected != actual:
            return {"prefix": trace[:index + 1], "expected": expected, "got": actual}
    return None


def hits(deck, variants):
    return {variant.name for variant in variants if any(failure(seq, variant) for seq in deck)}


def start_decks():
    schema = {"fields": {"t": {"type": "list", "min_size": WIDTH, "max_size": WIDTH,
                               "of": {"type": "str", "alphabet": EVENTS,
                                      "min_size": 1, "max_size": 1}}}}
    original = tuple("".join(row["t"]) for row in generate_inputs(schema, SLOTS, seed=0))
    # An explicitly different starting portfolio: short single-action probes
    # and one reachability probe. Both get the same adaptation rules below.
    einherjar = tuple(pad(event) for event in EVENTS) + (pad("HPT"),)
    return original, einherjar


def attack(pool, opponent, sent):
    detected = hits(opponent, pool)
    available = [(len(w), variant.name, variant) for variant, w in pool_witnesses(pool)
                 if variant.name not in detected and variant.name not in sent]
    return min(available, key=lambda x: (-x[0], x[1]))[2] if available else None


def pool_witnesses(pool):
    for variant in pool:
        w = shortest(variant)
        if w is None:
            raise ValueError(f"無可觀察差異：{variant.name}")
        yield variant, w


def covered_edges(deck):
    """Behavioral coverage of the reference model (idle padding is not a goal)."""
    covered = set()
    for trace in deck:
        state = START
        for event in trace:
            if event != "N":
                covered.add((state, event))
            state = ORACLE.step(state, event)
    return covered


def improve(deck, known, witness, protect_edges=False):
    """One replacement per turn, never loses a previously earned training hit."""
    before = hits(deck, known)
    prefixes = {witness}
    # The witnessed prefix is data; suffix search explores nearby traces, so
    # a useful response can also detect other defects without extra final slots.
    for event in EVENTS:
        if event != "N" and len(witness) < WIDTH:
            prefixes.add(witness + event)
            if len(witness) + 1 < WIDTH:
                prefixes.update(witness + event + tail for tail in EVENTS if tail != "N")
    candidates = sorted({pad(p) for p in prefixes})
    protected = covered_edges(deck) if protect_edges else set()
    best = deck
    best_count = len(before)
    checked = 0
    for trace in candidates:
        if trace in deck:
            continue
        for slot in range(SLOTS):
            new = deck[:slot] + (trace,) + deck[slot + 1:]
            checked += 1
            if protected and not protected <= covered_edges(new):
                continue
            after = hits(new, known)
            if before <= after and len(after) > best_count:
                best, best_count = new, len(after)
    return best, checked


@dataclass
class Team:
    deck: tuple
    known: list = field(default_factory=list)
    sent: set = field(default_factory=set)


def turn(attacker, defender, pool, protect_edges=False):
    variant = attack(pool, defender.deck, attacker.sent)
    if variant is None:
        return None
    attacker.sent.add(variant.name)
    defender.known.append(variant)
    witness = shortest(variant)
    old = defender.deck
    defender.deck, checked = improve(old, defender.known, witness, protect_edges)
    return {"wrong_version": variant.name, "witness": failure(witness, variant),
            "replaced": defender.deck != old, "candidate_decks_checked": checked,
            "defender_known_hits": len(hits(defender.deck, defender.known))}


def _final():
    from experiments.lending_final import final_mutants
    return tuple(final_mutants())


def prepare(*, limit=MAX_ROUNDS, starts=None, protect_edges=False):
    if not 1 <= limit <= MAX_ROUNDS:
        raise ValueError("輪數超出安全停手範圍")
    original, einherjar = start_decks() if starts is None else starts
    for deck in (original, einherjar):
        if len(deck) != SLOTS or any(len(seq) != WIDTH or set(seq) - set(EVENTS) for seq in deck):
            raise ValueError("起始題庫必須使用共同預算")
    demon, warrior = Team(original), Team(einherjar)
    pool = tuple(training_mutants())
    rounds = []
    stop = "回合上限"
    for index in range(1, limit + 1):
        exchanges = {}
        # Alternate initiative. Neither side gets two turns first in a row.
        with_initiative = (("goetia", demon, warrior), ("einherjar", warrior, demon))
        if index % 2 == 0:
            with_initiative = with_initiative[::-1]
        for seat, attacker, defender in with_initiative:
            exchanges[seat] = turn(attacker, defender, pool, protect_edges)
        rounds.append({"round": index, "first": with_initiative[0][0], **exchanges})
        if all(exchange is None for exchange in exchanges.values()):
            stop = "訓練池已無未上場又能漏過對手的錯版"
            break

    return (original, einherjar), (demon.deck, warrior.deck), pool, rounds, stop


def campaign(*, limit=MAX_ROUNDS, final_loader=_final, starts=None):
    (original, einherjar), (demon, warrior), pool, rounds, stop = prepare(limit=limit, starts=starts)
    # Do not import the final fixture until the two decks can no longer change.
    final = final_loader()
    if any((state, event) in TRAIN_EDGES for v in final for state, event, _ in v.changes):
        raise ValueError("決戰混入訓練用的狀態轉移")
    scores = {}
    for name, before, after in (("goetia", original, demon), ("einherjar", einherjar, warrior)):
        initial, final_hits = hits(before, final), hits(after, final)
        scores[name] = {"before": len(initial), "after": len(final_hits), "total": len(final),
                        "new": sorted(final_hits - initial), "lost": sorted(initial - final_hits),
                        "misses": sorted({v.name for v in final} - final_hits),
                        "training_hits": len(hits(after, pool)), "deck": after,
                        "promoted": initial < final_hits}
    a, b = (scores[key]["after"] for key in ("goetia", "einherjar"))
    verdict = "goetia" if a > b else "einherjar" if b > a else "tie"
    return {"format": "ragnarok-spar-1", "trace_budget": SLOTS, "events_per_trace": WIDTH,
            "training_variants": len(pool), "rounds": rounds, "stop": stop,
            "scores": scores, "verdict": verdict}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, choices=range(1, MAX_ROUNDS + 1), default=MAX_ROUNDS)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    encoded = json.dumps(campaign(limit=args.rounds), ensure_ascii=False, indent=2)
    if args.out:
        with args.out.open("x", encoding="utf-8") as f:
            f.write(encoded + "\n")
    print(encoded)


if __name__ == "__main__":
    main()

"""Ragnarok referee for the deterministic case-generator lane (Python 3.10+)."""
import argparse
from collections import deque
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re


N, WIDTH = 14, 12
ARMS = ("main", "valhalla-ab")


def fingerprint(payload):
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def machine(model, alphabet):
    edges, shown = model["edges"], model["observe"]
    require(bool(edges) and len(edges) <= 128 and set(shown) == set(edges)
            and model["start"] in edges, "invalid state labels")
    require(all(isinstance(value, str) for value in shown.values()), "observations must be strings")
    for outgoing in edges.values():
        require(set(outgoing) == set(alphabet)
                and all(target in edges for target in outgoing.values()), "invalid transition")
    return model


def public_board(board):
    require(board.get("protocol") == "ragnarok-generator-v1", "unsupported protocol")
    require(board["mode"] in ("rehearsal", "ragnarok"), "unsupported mode")
    require(set(board["pins"]) == set(ARMS)
            and all(re.fullmatch(r"[a-f0-9]{40}", s) for s in board["pins"].values())
            and len(set(board["pins"].values())) == 2, "two distinct commit pins required")
    seeds = board["seeds"]
    require(len(seeds) == 3 and all(type(s) is int for s in seeds)
            and len(set(seeds)) == 3, "three distinct integer seeds required")
    require(1 <= len(board["tasks"]) <= 12 and
            (board["mode"] != "ragnarok" or len(board["tasks"]) >= 3), "invalid number of tasks")
    for key, task in board["tasks"].items():
        alpha = task["alphabet"]
        require(bool(key) and 3 <= len(alpha) <= 12 and "." in alpha and len(set(alpha)) == len(alpha)
                and all(32 <= ord(e) < 127 for e in alpha), "invalid alphabet")
        model = machine(task["model"], alpha)
        require(all(row["."] == state for state, row in model["edges"].items()),
                "dot is reserved for reference no-op padding")
    return board


def observable(model, trace):
    s = model["start"]
    output = [model["observe"][s]]
    for event in trace:
        s = model["edges"][s][event]
        output.append(model["observe"][s])
    return output


def distance(reference, other, alphabet):
    queue = deque([(reference["start"], other["start"], 0)])
    seen = set()
    while queue:
        a, b, depth = queue.popleft()
        if (a, b) in seen:
            continue
        seen.add((a, b))
        if reference["observe"][a] != other["observe"][b]:
            return depth
        for event in alphabet:
            queue.append((reference["edges"][a][event], other["edges"][b][event], depth + 1))
    return None


def check_cases(board, packet):
    require(packet["board"] == fingerprint(board), "private packet belongs to another board")
    require(set(packet["cases"]) == set(board["tasks"]), "private packet has different tasks")
    for key, cases in packet["cases"].items():
        task = board["tasks"][key]
        require(2 <= len(cases) <= 100 and len({c["id"] for c in cases}) == len(cases),
                "cases must have unique identifiers")
        require(all(isinstance(c["id"], str) and c["id"] for c in cases), "invalid case id")
        require(any(c["family"] is None for c in cases), "a correct control is required")
        families = {c["family"] for c in cases if c["family"] is not None}
        require(bool(families) and all(isinstance(f, str) and f for f in families),
                "task must have fault families")
        for c in cases:
            variant = machine(c["model"], task["alphabet"])
            steps = distance(task["model"], variant, task["alphabet"])
            require((steps is None) if c["family"] is None else (steps is not None and 1 <= steps <= WIDTH),
                    "wrong control label, initial mismatch, or fault lies beyond the scoring budget")


def validate_deck(deck, alphabet):
    require(isinstance(deck, list) and len(deck) == N and
            all(isinstance(trace, str) and len(trace) == WIDTH and not set(trace) - set(alphabet)
                for trace in deck), f"each deck must contain exactly {N} traces of {WIDTH} legal events")
    return deck


def validate_submission(board, submitted):
    arm = submitted["arm"]
    require(arm in ARMS and submitted["commit"] == board["pins"][arm], "submission pin mismatch")
    require(submitted["board"] == fingerprint(board), "submission belongs to another board")
    decks = submitted["decks"]
    require(set(decks) == set(board["tasks"]), "submission has different tasks")
    for name, task in board["tasks"].items():
        require(set(decks[name]) == {str(s) for s in board["seeds"]}, "submission has different seeds")
        for deck in decks[name].values():
            validate_deck(deck, task["alphabet"])
    return arm


def score(board, packet, submissions):
    public_board(board)
    require(len(submissions) == 2, "exactly two submissions required")
    by_arm = {validate_submission(board, p): p for p in submissions}
    require(set(by_arm) == set(ARMS), "both arms are required before opening the score")
    check_cases(board, packet)
    rows, ranks, false_controls = {}, {}, {}
    for arm, entry in by_arm.items():
        breakdown, task_scores, controls = {}, [], 0
        for name, spec in board["tasks"].items():
            cases = packet["cases"][name]
            families = {c["family"] for c in cases if c["family"] is not None}
            seed_scores, details = [], {}
            for seed, deck in entry["decks"][name].items():
                reference = [observable(spec["model"], t) for t in deck]
                found = [c for c in cases if any(observable(c["model"], t) != expected
                                                for t, expected in zip(deck, reference))]
                got = sorted({c["family"] for c in found if c["family"] is not None})
                false = sorted(c["id"] for c in found if c["family"] is None)
                details[seed] = {"matched_families": got, "families": sorted(families),
                                 "case_hits": sorted(c["id"] for c in found if c["family"] is not None),
                                 "false_controls": false}
                controls += len(false)
                seed_scores.append(Fraction(len(got), len(families)))
            task_scores.append(sum(seed_scores) / len(seed_scores))
            breakdown[name] = details
        ranks[arm] = sum(task_scores) / len(task_scores)
        rows[arm] = breakdown
        false_controls[arm] = controls
    x, y = ARMS
    winner = ("invalid-referee-run" if any(false_controls.values()) else
              "tie" if ranks[x] == ranks[y] else max(ARMS, key=ranks.__getitem__))
    return {"mode": board["mode"], "board": fingerprint(board),
            "private_packet": fingerprint(packet), "pins": board["pins"],
            "submission_fingerprints": {a: fingerprint(s) for a, s in by_arm.items()},
            "budget": {"traces": N, "events_per_trace": WIDTH}, "result": winner,
            "macro_family_recall": {a: str(f) for a, f in ranks.items()},
            "false_controls": false_controls, "tasks": rows}


def rehearsal():
    # Deliberately public toy. This packet is never accepted as a final board.
    ref = {"start": "a", "observe": {"a": "closed", "b": "open"},
           "edges": {"a": {"O": "b", "C": "a"}, "b": {"O": "b", "C": "a"}}}
    control = {"start": "b", "observe": {"b": "closed", "a": "open"},
               "edges": {"b": {"O": "a", "C": "b"}, "a": {"O": "a", "C": "b"}}}
    mutant = {"start": "a", "observe": ref["observe"],
              "edges": {"a": ref["edges"]["a"], "b": {"O": "b", "C": "b"}}}
    intermediate = {**ref, "observe": {"a": "closed", "b": "closed"}}
    for m in (ref, control, mutant, intermediate):
        for state, edges in m["edges"].items():
            edges["."] = state
    public = {"mode": "rehearsal", "protocol": "ragnarok-generator-v1",
              "pins": {ARMS[0]: "1"*40, ARMS[1]: "2"*40}, "seeds": [3, 5, 7],
              "tasks": {"public-toggle": {"alphabet": ".OC", "model": ref}}}
    private = {"board": fingerprint(public), "cases": {"public-toggle": [
        {"id": "renamed-control", "family": None, "model": control},
        {"id": "stays-open", "family": "close", "model": mutant},
        {"id": "misses-open-observation", "family": "open", "model": intermediate},
    ]}}
    submissions = [{"arm": a, "commit": public["pins"][a], "board": fingerprint(public),
                    "decks": {"public-toggle": {str(i): [word] * N for i in public["seeds"]}}}
                   for a, word in zip(ARMS, ("O" * WIDTH, "OC" * (WIDTH // 2)))]
    return public, private, submissions


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("rehearsal")
    digest = commands.add_parser("digest")
    digest.add_argument("file")
    run = commands.add_parser("score")
    run.add_argument("--expect-packet", required=True, help="private packet commitment published before submissions")
    for name in ("board", "private", "entry1", "entry2"):
        run.add_argument(name)
    args = cli.parse_args()
    try:
        if args.command == "digest":
            print(fingerprint(read(args.file)))
            return
        if args.command == "rehearsal":
            result = score(*rehearsal())
        else:
            board, private = read(args.board), read(args.private)
            require(board["mode"] == "ragnarok", "use rehearsal for public toys")
            require(fingerprint(private) == args.expect_packet, "private packet commitment mismatch")
            result = score(board, private, [read(args.entry1), read(args.entry2)])
    except (ValueError, KeyError, TypeError, OSError) as e:
        cli.error(str(e))
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

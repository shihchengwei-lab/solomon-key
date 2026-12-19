"""December 19 public contract and judge-only ordinary correctness variants."""
import json
from pathlib import Path
import sys
from arena.referee import fingerprint, public_board, check_cases


def table(alphabet, start, observe, step):
    ids, states = {start: "s0"}, [start]
    edges, shown = {}, {}
    for state in states:
        ident = ids[state]
        shown[ident] = observe(state)
        row = edges[ident] = {}
        for char in alphabet:
            nxt = step(state, char)
            if nxt not in ids:
                ids[nxt] = f"s{len(ids)}"
                states.append(nxt)
            row[char] = ids[nxt]
    return {"start": "s0", "edges": edges, "observe": shown}


def renamed(machine):
    return {"start": "x" + machine["start"],
            "edges": {"x" + s: {e: "x" + n for e, n in row.items()} for s, row in machine["edges"].items()},
            "observe": {"x" + s: out for s, out in machine["observe"].items()}}


def one(f):
    return lambda last, event: last if last is not None or event == "." else str(f(event))


def locker(count, member):
    if count == 0:
        return 0
    return min(14, max(0, 3 * count + 2 - 2 * member))


def grade(value):
    magnitude = abs(value)
    result = (magnitude + 2) // 5
    return min(3, result) * (-1 if value < 0 else 1)


LOCK = dict(zip("ABCDEFGH", ((0, 0), (0, 1), (1, 0), (1, 1), (3, 0), (4, 0), (5, 0), (5, 1))))
GRADE = dict(zip("ABCDEFGH", (-18, -13, -8, -2, 2, 3, 8, 18)))


def reading_room(s, event):
    inside, admission, entries = s
    if event == "I" and admission and inside < 3:
        return inside + 1, admission, min(4, entries + 1)
    if event == "O" and inside:
        return inside - 1, admission, entries
    if event == "C":
        return inside, False, entries
    if event == "R":
        return inside, True, entries
    if event == "D" and not inside:
        return 0, admission, 0
    return s


def playback(s, event):
    position, playing, loop = s
    if event == "P" and (position < 3 or loop):
        return position, True, loop
    if event == "U":
        return position, False, loop
    if event == "L":
        return position, playing, not loop
    if event == "T" and playing:
        return (position + 1, True, loop) if position < 3 else ((0, True, loop) if loop else (3, False, loop))
    if event == "S":
        return 1, playing, loop
    return s


def replace_on(step, state, event, wrong):
    return lambda s, e: wrong if (s, e) == (state, event) else step(s, e)


def add_models():
    tasks, panels = {}, {}
    def register(key, alphabet, start, obs, ref, variants):
        model = table(alphabet, start, obs, ref)
        tasks[key] = {"alphabet": alphabet, "model": model}
        panels[key] = [{"id": "renamed-correct", "family": None, "model": renamed(model)}]
        for label, family, bad in variants:
            panels[key].append({"id": label, "family": family,
                                "model": table(alphabet, start, obs, bad)})
    def scalar(key, inp, fn, variants):
        register(key, "." + "".join(inp), None, lambda s: "waiting" if s is None else s,
                 one(lambda e: fn(inp[e])),
                 [(label, family, one(lambda e, mutant=mutant: mutant(inp[e])))
                  for label, family, mutant in variants])
    scalar("locker-fee", LOCK, lambda x: locker(*x), [
        ("fee-on-empty-nonmember", "zero-items", lambda x: 2 if x == (0, 0) else locker(*x)),
        ("fee-on-empty-member", "zero-items", lambda x: 2 if x == (0, 1) else locker(*x)),
        ("no-member-waiver", "membership", lambda x: locker(x[0], 0)),
        ("cap-one-too-low", "ceiling", lambda x: min(13, locker(*x))),
        ("one-item-fee-omitted", "setup-fee", lambda x: locker(*x) - 2 if x[0] == 1 else locker(*x)),
    ])
    scalar("signed-quantization", GRADE, grade, [
        ("floor-negative", "sign-rounding", lambda x: x // 5 if x in (-8, -2) else grade(x)),
        ("round-positive-near-boundary", "rounding-threshold", lambda x: grade(x) - 1 if x == 3 else grade(x)),
        ("clip-only-positive", "clipping", lambda x: -4 if x == -18 else grade(x)),
        ("clip-too-early", "clipping", lambda x: max(-2, min(2, grade(x)))),
        ("positive-three-steps-read-wrong", "positive-output", lambda x: 1 if x == 8 else grade(x)),
    ])
    def obs(s):
        return json.dumps(s, separators=(",", ":"))
    def stateful(key, al, start, step, variants):
        register(key, al, start, obs, step,
                 [(label, family, replace_on(step, at, event, bad))
                  for label, family, at, event, bad in variants])
    stateful("reading-room", ".IOCRD", (0, True, 0), reading_room, [
        ("late-closed-admission", "closed-admission", (2, False, 3), "I", (3, False, 4)),
        ("leave-while-closed-erases-entry", "entry-history", (2, False, 4), "O", (1, False, 3)),
        ("start-new-day-with-occupants", "day-reset", (1, True, 4), "D", (1, True, 0)),
        ("reopen-loses-occupant", "reopen", (3, False, 3), "R", (2, True, 3)),
        ("full-admission-overshoots", "capacity", (3, True, 3), "I", (4, True, 4)),
    ])
    stateful("playback", ".PULTS", (0, False, False), playback, [
        ("resume-shifts-playhead", "resume", (2, False, True), "P", (1, True, True)),
        ("tick-at-end-loop-pauses", "end-loop", (3, True, True), "T", (3, False, True)),
        ("pause-then-tick-moves", "paused-clock", (2, False, False), "T", (3, False, False)),
        ("seek-from-final-loop-loses-loop", "seek", (3, True, True), "S", (1, True, False)),
        ("turn-loop-off-midpoint-resets", "loop-switch", (2, True, True), "L", (0, True, False)),
    ])
    return tasks, panels


if __name__ == "__main__":
    main, valhalla, referee, out = sys.argv[1:]
    tasks, panels = add_models()
    board = {"mode": "ragnarok", "protocol": "ragnarok-generator-v1",
             "pins": {"main": main, "valhalla-ab": valhalla},
             "seeds": [389, 457, 509], "tasks": tasks}
    private = {"board": fingerprint(board), "cases": panels}
    check_cases(public_board(board), private)
    commitment = {"board": fingerprint(board), "private_packet": fingerprint(private),
                  "referee_commit": referee, "pins": board["pins"]}
    for name, item in (("board", board), ("private", private), ("commitment", commitment)):
        (Path(out) / (name + ".json")).write_text(json.dumps(item, sort_keys=True, separators=(",", ":")) + "\n")

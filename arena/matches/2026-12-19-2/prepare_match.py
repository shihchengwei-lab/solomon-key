"""Second December 19 Ragnarok match: new unseen contracts, seeds and judge-only variants."""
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


def parking(hours, weekend):
    if hours <= 1:
        return 0
    fee = 25 * (hours - 1)
    if weekend:
        fee = fee * 3 // 2
    return min(150, fee)


def band(t):
    if t <= -6:
        return 0
    if t <= 4:
        return 1
    if t <= 17:
        return 2
    if t <= 29:
        return 3
    return 4


PARK = dict(zip("ABCDEFGH", ((0, 0), (1, 0), (2, 0), (5, 0), (9, 0), (2, 1), (3, 1), (8, 1))))
TEMP = dict(zip("ABCDEFGH", (-12, -5, 0, 4, 5, 17, 18, 40)))


def vending(s, event):
    credit, locked, sold = s
    if event == "L":
        return credit, not locked, sold
    if locked:
        return s
    if event == "Q" and credit < 4:
        return credit + 1, locked, sold
    if event == "B" and credit >= 3 and sold < 2:
        return credit - 3, locked, sold + 1
    if event == "R":
        return 0, locked, sold
    return s


def elevator(s, event):
    floor, door, service = s
    if event == "U" and not door and not service and floor < 3:
        return floor + 1, door, service
    if event == "D" and not door and not service and floor > 0:
        return floor - 1, door, service
    if event == "O":
        return floor, True, service
    if event == "C":
        return floor, False, service
    if event == "S" and floor == 0:
        return floor, door, not service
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
            panels[key].append({"id": label, "family": family, "model": table(alphabet, start, obs, bad)})

    def scalar(key, inp, fn, variants):
        register(key, "." + "".join(inp), None, lambda s: "waiting" if s is None else s,
                 one(lambda e: fn(inp[e])),
                 [(label, family, one(lambda e, mutant=mutant: mutant(inp[e])))
                  for label, family, mutant in variants])

    scalar("parking-fee", PARK, lambda x: parking(*x), [
        ("charges-zero-hours", "zero-hours", lambda x: 25 if x == (0, 0) else parking(*x)),
        ("charges-first-hour", "first-hour", lambda x: 25 if x == (1, 0) else parking(*x)),
        ("no-weekend-surcharge", "weekend", lambda x: parking(x[0], 0)),
        ("no-cap", "cap", lambda x: (25 * (x[0] - 1) * (3 if x[1] else 2) // 2) if x[0] > 1 else 0),
        ("weekend-rounds-up", "rounding", lambda x: 38 if x == (2, 1) else parking(*x)),
    ])
    scalar("temperature-band", TEMP, band, [
        ("low-edge-exclusive", "low-boundary", lambda t: 0 if t == -5 else band(t)),
        ("zero-misbanded", "zero", lambda t: 2 if t == 0 else band(t)),
        ("mid-edge-late", "mid-boundary", lambda t: 1 if t == 5 else band(t)),
        ("upper-edge-early", "upper-boundary", lambda t: 3 if t == 17 else band(t)),
        ("top-band-missing", "top-band", lambda t: 3 if t >= 30 else band(t)),
    ])

    def obs(s):
        return json.dumps(s, separators=(",", ":"))

    def stateful(key, al, start, step, variants):
        register(key, al, start, obs, step,
                 [(label, family, replace_on(step, at, event, bad))
                  for label, family, at, event, bad in variants])

    stateful("vending", ".QBRL", (0, False, 0), vending, [
        ("buy-with-two-coins", "price", (2, False, 0), "B", (0, False, 1)),
        ("insert-while-locked", "lock-insert", (1, True, 0), "Q", (2, True, 0)),
        ("refund-while-locked", "lock-refund", (3, True, 0), "R", (0, True, 0)),
        ("overfill-credit", "capacity", (4, False, 0), "Q", (5, False, 0)),
        ("sold-out-takes-credit", "sold-out", (3, False, 2), "B", (0, False, 2)),
    ])
    stateful("elevator", ".UDOCS", (0, False, False), elevator, [
        ("moves-with-door-open", "door-interlock", (1, True, False), "U", (2, True, False)),
        ("overshoots-top", "top-limit", (3, False, False), "U", (4, False, False)),
        ("service-away-from-ground", "service-floor", (2, False, False), "S", (2, False, True)),
        ("moves-in-service", "service-lock", (0, False, True), "U", (1, False, True)),
        ("close-loses-floor", "door-close", (2, True, False), "C", (0, False, False)),
    ])
    return tasks, panels


if __name__ == "__main__":
    main, valhalla, referee, out = sys.argv[1:]
    tasks, panels = add_models()
    board = {"mode": "ragnarok", "protocol": "ragnarok-generator-v1",
             "pins": {"main": main, "valhalla-ab": valhalla},
             "seeds": [613, 701, 787], "tasks": tasks}
    private = {"board": fingerprint(board), "cases": panels}
    check_cases(public_board(board), private)
    commitment = {"board": fingerprint(board), "private_packet": fingerprint(private),
                  "referee_commit": referee, "pins": board["pins"]}
    for name, item in (("board", board), ("private", private), ("commitment", commitment)):
        (Path(out) / (name + ".json")).write_text(json.dumps(item, sort_keys=True, separators=(",", ":")) + "\n")

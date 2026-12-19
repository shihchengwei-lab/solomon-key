"""巴欽第二版題庫：狀態機題目與錯誤版本（每題 6 個種子）。

訓練題是兩場出題器比賽的八題（已公開）；保留題是另外寫的四題，只記分。
每一題有一個改名的正確版本（控制組）和五個錯誤家族。
"""
import json
from pathlib import Path
import sys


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


def add_models_match1():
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




# ---- 第二場 ----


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


def add_models_match2():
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




# ---- 保留題（沒出現在任何比賽）----
SHIP = dict(zip("ABCDEFGH", ((0, 0), (1, 0), (5, 0), (6, 0), (20, 0), (1, 1), (10, 1), (30, 1))))


def shipping(w, express):
    if w == 0:
        return 0
    cost = 60 if w <= 5 else 60 + 10 * (w - 5)
    if express:
        cost *= 2
    return min(300, cost)


def turnstile(s, event):
    credit, alarm, passes = s
    if event == "C" and not alarm:
        return min(2, credit + 1), alarm, passes
    if event == "P":
        if credit > 0:
            return credit - 1, alarm, min(3, passes + 1)
        return credit, True, passes
    if event == "R":
        return credit, False, passes
    return s


LIMIT = (4, 1, 3)


def traffic(s, event):
    phase, timer, emergency = s
    if event == "E":
        return (2, 0, True) if not emergency else (2, 0, False)
    if event == "T":
        if emergency:
            return s
        timer += 1
        if timer >= LIMIT[phase]:
            return (phase + 1) % 3, 0, False
        return phase, timer, False
    if event == "B" and phase == 0 and timer < 2:
        return 0, 2, emergency
    return s


CODE = "3121"


def pinlock(s, event):
    progress, fails, opened = s
    if event == "X":
        return 0, fails, False
    if event not in CODE or fails >= 3 or opened:
        return s
    if event == CODE[progress]:
        if progress + 1 == len(CODE):
            return 0, 0, True
        return progress + 1, fails, False
    return (1 if event == CODE[0] else 0), min(3, fails + 1), False


def add_models_heldout():
    tasks, panels = {}, {}

    def register(key, alphabet, start, obs, ref, variants):
        model = table(alphabet, start, obs, ref)
        tasks[key] = {"alphabet": alphabet, "model": model}
        panels[key] = [{"id": "renamed-correct", "family": None, "model": renamed(model)}]
        for label, family, bad in variants:
            panels[key].append({"id": label, "family": family, "model": table(alphabet, start, obs, bad)})

    register("shipping", "." + "".join(SHIP), None, lambda s: "waiting" if s is None else s,
             one(lambda e: shipping(*SHIP[e])),
             [(label, family, one(lambda e, mutant=mutant: mutant(SHIP[e])))
              for label, family, mutant in [
                  ("zero-weight-charged", "zero", lambda x: 60 if x == (0, 0) else shipping(*x)),
                  ("boundary-five-extra", "boundary", lambda x: 70 if x == (5, 0) else shipping(*x)),
                  ("express-not-doubled", "express", lambda x: 110 if x == (10, 1) else shipping(*x)),
                  ("no-cap", "cap", lambda x: 620 if x == (30, 1) else shipping(*x)),
                  ("per-kg-ignored", "per-kg", lambda x: 60 if x == (6, 0) else shipping(*x)),
              ]])

    def obs(s):
        return json.dumps(s, separators=(",", ":"))

    def stateful(key, al, start, step, variants):
        register(key, al, start, obs, step,
                 [(label, family, replace_on(step, at, event, bad)) for label, family, at, event, bad in variants])

    stateful("turnstile", ".CPR", (0, False, 0), turnstile, [
        ("coin-during-alarm", "alarm-coin", (0, True, 3), "C", (1, True, 3)),
        ("push-free-pass", "free-pass", (0, False, 2), "P", (0, False, 3)),
        ("credit-overflow", "credit-cap", (2, False, 3), "C", (3, False, 3)),
        ("reset-loses-passes", "reset", (0, True, 2), "R", (0, False, 0)),
        ("pass-counter-wraps", "pass-cap", (1, False, 3), "P", (0, False, 0)),
    ])
    stateful("traffic", ".TEB", (0, 0, False), traffic, [
        ("yellow-too-long", "yellow", (1, 0, False), "T", (1, 1, False)),
        ("button-in-red", "button-phase", (2, 1, False), "B", (2, 2, False)),
        ("emergency-exit-to-green", "emergency-exit", (2, 0, True), "E", (0, 0, False)),
        ("button-late-green", "button-late", (0, 2, False), "B", (0, 3, False)),
        ("red-to-yellow", "cycle-order", (2, 2, False), "T", (1, 0, False)),
    ])
    stateful("pinlock", ".123X", (0, 0, False), pinlock, [
        ("lockout-late", "lockout", (0, 2, False), "2", (0, 2, False)),
        ("restart-forgets-first-digit", "restart", (2, 0, False), "3", (0, 1, False)),
        ("open-keeps-fails", "fail-reset", (3, 2, False), "1", (0, 2, True)),
        ("clear-keeps-open", "close", (0, 0, True), "X", (0, 0, True)),
        ("digit-after-lockout", "lockout-input", (0, 3, False), "3", (1, 3, False)),
    ])
    return tasks, panels


# 第二版題庫：每題的種子從 3 個加到 6 個，前 3 個跟第一版一樣，後 3 個是新加的。
SEEDS = {"match1": [389, 457, 509, 541, 571, 599], "match2": [613, 701, 787, 809, 823, 857],
         "heldout": [101, 211, 307, 401, 433, 463]}
GROUPS = {"match1": add_models_match1, "match2": add_models_match2, "heldout": add_models_heldout}


def build():
    out = {}
    for group, fn in GROUPS.items():
        t, p = fn()
        out[group] = {"seeds": SEEDS[group], "tasks": t, "cases": p}
    return out


if __name__ == "__main__":
    Path(sys.argv[1] if len(sys.argv) > 1 else "tasks.json").write_text(
        json.dumps(build(), ensure_ascii=False, sort_keys=True, indent=1), encoding="utf-8")

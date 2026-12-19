"""Lamport vs 但他林：比較擲筊草稿與必須顯式選擇的有限狀態契約。"""
import argparse
from collections import deque
from dataclasses import dataclass
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHENG, XIAO, YIN = "聖筊", "笑筊", "陰筊"
AGREE, DENY, PENDING = "同意", "不同意", "未決定"
EVENTS = (XIAO, SHENG, YIN)
LIMIT = 9
WINDOWS = ("all-tosses", "exclude-laughs")
AFTER_AGREE = ("stop", "veto-in-window")
DEFAULT_DANTALION = ("all-tosses", "stop")


@dataclass(frozen=True)
class State:
    counted: int = 0
    streak: int = 0
    verdict: str = PENDING


@dataclass(frozen=True)
class Policy:
    window: str
    after_agree: str

    def __post_init__(self):
        if self.window not in WINDOWS or self.after_agree not in AFTER_AGREE:
            raise ValueError("兩項政策都必須明確指定")

    def step(self, state, event):
        if event not in EVENTS:
            raise ValueError(f"不在此模型的輸入種類：{event!r}")
        if (state.counted == LIMIT or state.verdict == DENY
                or (state.verdict == AGREE and self.after_agree == "stop")):
            return state
        counted = state.counted + (self.window == "all-tosses" or event != XIAO)
        if event == YIN:
            return State(counted, 0, DENY)
        streak = min(3, state.streak + 1) if event == SHENG else 0
        verdict = AGREE if streak == 3 else state.verdict
        return State(counted, streak, verdict)

    def outcome(self, events):
        state = State()
        for event in events:
            state = self.step(state, event)
        return state.verdict


def earliest_difference(left, right):
    """BFS on the product of two deterministic machines; the first witness is shortest."""
    start = (State(), State())
    queue = deque([(start, ())])
    seen = {start}
    while queue:
        (a, b), prefix = queue.popleft()
        if a.verdict != b.verdict:
            return {"tosses": prefix, "left": a.verdict, "right": b.verdict}
        for event in EVENTS:
            nxt = left.step(a, event), right.step(b, event)
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, prefix + (event,)))
    return None


def variants(window=None, after_agree=None):
    return tuple(Policy(w, a) for w, a in itertools.product(
        WINDOWS if window is None else (window,), AFTER_AGREE if after_agree is None else (after_agree,)))


def questions(window=None, after_agree=None):
    choices = variants(window, after_agree)
    prompts = {
        "window": "笑筊會打斷連續聖筊。它也占九次上限的一次嗎？",
        "after_agree": "湊滿三個聖筊後，九次內如果再出現陰筊，能推翻同意嗎？",
    }
    result = {}
    for key, prompt in prompts.items():
        matching = [(a, b) for a, b in itertools.combinations(choices, 2)
                    if getattr(a, key) != getattr(b, key)
                    and sum(getattr(a, k) != getattr(b, k) for k in prompts) == 1]
        witnesses = [(a, b, earliest_difference(a, b)) for a, b in matching]
        witnesses = [(a, b, w) for a, b, w in witnesses if w is not None]
        if witnesses:
            a, b, w = min(witnesses, key=lambda item: len(item[2]["tosses"]))
            result[key] = {"question": prompt, "witness": w,
                           "options": [getattr(a, key), getattr(b, key)],
                           "same_other_policy": {k: getattr(a, k) for k in prompts if k != key}}
    return result


def table(policy):
    """Generate a portable draft table; no question is resolved by default."""
    states = [State()]
    indexes = {states[0]: 0}
    rows = []
    for state in states:
        successors = {}
        for event in EVENTS:
            nxt = policy.step(state, event)
            if nxt not in indexes:
                indexes[nxt] = len(states)
                states.append(nxt)
            successors[event] = indexes[nxt]
        rows.append({"verdict": state.verdict, "counted": state.counted,
                     "streak": state.streak, "on": successors})
    return {"format": "lamport-poe-draft-1", "start": 0, "policy": vars(policy), "states": rows}


def replay_dantalion():
    """Recheck the checked-in, unsealed draft; do not use a model or seal it."""
    from examples.poe import contract as draft

    selected = Policy(*DEFAULT_DANTALION)
    checks = 0
    mismatches = []
    # All strings up to nine, plus each possible tenth toss after every
    # nine-toss prefix. This is finite replay, not a proof about untested APIs.
    for length in range(LIMIT + 2):
        for tosses in itertools.product(EVENTS, repeat=length):
            choice = selected.outcome(tosses)
            inp = {"tosses": list(tosses)}
            admitted = [out for out in (AGREE, DENY, PENDING)
                        if all(r["check"](inp, out) for r in draft.RULES)]
            checks += 1
            if admitted != [choice] and len(mismatches) < 3:
                mismatches.append({"tosses": tosses, "draft": admitted, "machine": choice})
    return {"archive": "examples/poe/contract.py", "questions": len(draft.QUESTIONS),
            "policy_in_draft": vars(selected), "cases": checks, "matched": not mismatches,
            "sample_mismatches": mismatches}


def campaign():
    unresolved = questions()
    replay = replay_dantalion()
    return {"format": "ragnarok-lamport-1", "scenario": "擲筊判定",
            "semantic_choices": unresolved, "provisional": bool(unresolved),
            "dantalion": replay,
            "disposition": "complementary" if replay["matched"] else "draft_disagreement"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command")
    trial = sub.add_parser("trial", help="重放但他林草稿並展示未決策的差異")
    trial.add_argument("--out", type=Path)
    inspect = sub.add_parser("inspect", help="只看還沒決定的問題與最短反例")
    build = sub.add_parser("compile", help="兩個決策都明確後，輸出狀態表草稿")
    for command in (inspect, build):
        command.add_argument("--window", choices=WINDOWS, required=command is build)
        command.add_argument("--after-agree", choices=AFTER_AGREE, required=command is build)
    args = parser.parse_args()
    if args.command == "compile":
        result = table(Policy(args.window, args.after_agree))
    elif args.command == "inspect":
        unresolved = questions(args.window, args.after_agree)
        result = {"provisional": bool(unresolved), "questions": unresolved}
    else:
        result = campaign()
    encoded = json.dumps(result, ensure_ascii=False, indent=2)
    if getattr(args, "out", None):
        with args.out.open("x", encoding="utf-8") as f:
            f.write(encoded + "\n")
    print(encoded)


if __name__ == "__main__":
    main()

"""Persistent bounded seasons: promotion, handoff, and a genuinely fresh panel each season."""
import argparse
from dataclasses import asdict
from collections import deque
import itertools
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

import ragnarok_forge as forge
import ragnarok_meta as meta
from experiments.forge_final import holdout
from experiments.season_tasks import identity, pair

PROTOCOL = "ragnarok-seasons-1"
SEASON_CAP = 64
SCREEN = 2
BASELINE = "incumbent"


def encode(arity, prefilter, splice, suffix, offset):
    return f"{arity}:{int(prefilter)}:{int(splice)}:{suffix}:{offset}"


def decode(key):
    arity, prefilter, splice, suffix, offset = map(int, key.split(":"))
    if (arity not in (1, 2) or prefilter not in (0, 1) or splice not in (0, 1)
            or suffix not in (0, 1, 2) or offset not in range(0, 32, 4)):
        raise ValueError(f"未知的策略：{key}")
    return meta.Method(arity, bool(prefilter), bool(splice), suffix), offset


def genome():
    return (encode(*params) for params in itertools.product(
        (1, 2), (True, False), (False, True), (1, 2, 0), range(0, 32, 4)))


def cold_start():
    return {"format": PROTOCOL, "incumbent": BASELINE, "done": 0, "history": [],
            "queued": [encode(2, True, False, 1, 0), encode(1, True, False, 1, 0)],
            "screened": [], "promotions": [], "fixtures": []}


def run(task, key):
    faults = forge.training(task)
    witnesses = {fault.key: forge.shortest_training_witness(task, fault) for fault in faults}
    counts = {"planned": 0, "blocked_in_planner": 0}
    if key == BASELINE:
        custom = None
    else:
        method, offset = decode(key)
        custom = meta.planner(method, counts, offset=offset)
    deck, trace = forge.evolve(task, forge.initial_deck(task), key != BASELINE,
                              faults, witnesses, planner=custom)
    return deck, {**trace, **counts}


def _evaluate(tasks, contenders):
    # All descendants are frozen first. Same task, same three rounds and
    # same capped scoring budget; static planning work is recorded separately.
    frozen = {task.name: {key: run(task, key) for key in contenders} for task in tasks}
    summary = {}
    for task in tasks:
        faults = tuple(holdout(task))
        train = {x.key for x in forge.training(task)}
        if not faults or train.intersection(f.key for f in faults) or len({x.key for x in faults}) != len(faults):
            raise ValueError("保留題空白、重複或混入訓練錯版")
        measured = {}
        for key, (deck, trace) in frozen[task.name].items():
            observed = forge.score(task, deck, faults)
            measured[key] = (observed, {f.family for f in faults if f.key in observed}, trace)
        if len({x[2]["event_pairs_checked"] for x in measured.values()}) != 1:
            raise ValueError("兩邊評分預算不等")
        summary[task.name] = (len(faults), measured)
    return summary


def vs(results, incumbent, contender):
    old_families, new_families = set(), set()
    lost, rows = {}, []
    for name, (total, by_key) in results.items():
        a, af, at = by_key[incumbent]
        b, bf, bt = by_key[contender]
        old_families |= af
        new_families |= bf
        lost[name] = sorted(a - b)
        rows.append({"task": name, "total": total, "inc": len(a), "try": len(b),
                     "lost": len(a - b), "added": len(b - a),
                     "blocked": bt["blocked_in_planner"] + sum(r["coverage_vetoes"] for r in bt["rounds"]),
                     "stalled": not any(r["changed"] for r in bt["rounds"]),
                     "event_pairs_per_method": at["event_pairs_checked"],
                     "planning": [at["planned"], bt["planned"]]})
    promote, novel = forge.decision(lost, old_families, new_families)
    return {"promoted": promote, "novel": novel, "tasks": rows,
            "lost": sum(row["lost"] for row in rows), "added": sum(row["added"] for row in rows)}


def successors(key, outcome):
    method, offset = decode(key)
    m = asdict(method)
    if outcome["lost"] or any(r["blocked"] or r["stalled"] for r in outcome["tasks"]):
        yield encode(2, True, m["splice"], m["suffix"], offset)
        yield encode(m["arity"], True, m["splice"], m["suffix"], (offset + 4) % 32)
    if not outcome["novel"]:
        yield encode(m["arity"], m["prefilter"], True, m["suffix"], offset)
        yield encode(m["arity"], m["prefilter"], m["splice"], min(2, m["suffix"] + 1), offset)
    yield encode(m["arity"], m["prefilter"], m["splice"], m["suffix"], (offset + 4) % 32)


def advance(state):
    n = state["done"] + 1
    if n > SEASON_CAP:
        raise ValueError("已到本題表上限")
    incumbent = state["incumbent"]
    known = set(state["screened"])
    queue = deque(k for k in state["queued"] if k not in known and k != incumbent)
    screening = []
    for _ in range(SCREEN):
        method = queue.popleft() if queue else next(k for k in genome() if k not in known and k != incumbent)
        screening.append(method)
        known.add(method)
    # The first development panel is the already published Forge v1 tasks.
    # After that, the previous season's judged panel can inform screening.
    dev = forge.TASKS if n == 1 else pair(n - 1)
    dev_results = _evaluate(dev, [incumbent, *screening])
    ranked = [(k, vs(dev_results, incumbent, k)) for k in screening]
    challenger, _ = max(ranked, key=lambda item: (-item[1]["lost"], len(item[1]["novel"]), item[1]["added"]))

    # Only the frozen challenger and incumbent get new tasks. No runner-up
    # or retry can consume this panel; it becomes development next season.
    fresh = pair(n)
    fingerprints = [identity(task) for task in fresh]
    if len(set(fingerprints)) != len(fingerprints) or set(fingerprints).intersection(state["fixtures"]):
        raise ValueError("決戰題的狀態圖和切分重複")
    result = vs(_evaluate(fresh, (incumbent, challenger)), incumbent, challenger)
    for k in successors(challenger, result):
        if k not in known and k not in queue and k != incumbent:
            queue.append(k)
    verdict = {"season": n, "development": n - 1, "screened": screening, "challenger": challenger,
               "incumbent_before": incumbent, **result}
    return {"format": PROTOCOL, "incumbent": challenger if result["promoted"] else incumbent,
            "done": n, "history": state["history"] + [verdict], "queued": list(queue),
            "screened": state["screened"] + screening,
            "promotions": state["promotions"] + ([n] if result["promoted"] else []),
            "fixtures": state["fixtures"] + fingerprints}


def validate_state(state):
    if state["format"] != PROTOCOL or not 0 <= state["done"] <= SEASON_CAP:
        raise ValueError("接棒檔版本或季數不符")
    n = state["done"]
    if [r["season"] for r in state["history"]] != list(range(1, n + 1)):
        raise ValueError("接棒檔歷史不連續")
    if len(state["screened"]) != 2 * n or len(set(state["screened"])) != 2 * n:
        raise ValueError("開發篩選紀錄不符")
    expected_fixtures = [identity(task) for season in range(1, n + 1) for task in pair(season)]
    if state["fixtures"] != expected_fixtures or len(set(state["fixtures"])) != 2 * n:
        raise ValueError("保留題索引不符")
    for key in state["screened"] + state["queued"] + [state["incumbent"]]:
        if key != BASELINE:
            decode(key)
    expected = [r["season"] for r in state["history"] if r["promoted"]]
    if state["promotions"] != expected:
        raise ValueError("接棒檔授位紀錄不符")
    active = BASELINE
    for row in state["history"]:
        if row["incumbent_before"] != active:
            raise ValueError("接棒檔現任不連續")
        if row["promoted"]:
            active = row["challenger"]
    if state["incumbent"] != active:
        raise ValueError("接棒檔現任不符")


def save_state(path, state):
    # Atomic checkpoint on the same filesystem; after interruption the
    # previous or next completed season is available, never half a season.
    with NamedTemporaryFile(mode="w", encoding="utf-8", prefix=path.name + ".", dir=path.parent,
                            delete=False) as tmp:
        temp_path = Path(tmp.name)
        try:
            json.dump(state, tmp, ensure_ascii=False, separators=(",", ":"))
            tmp.write("\n")
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            tmp.close()
            temp_path.unlink(missing_ok=True)
            raise
    try:
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)


def execute(path, total, resume=False, on_season=lambda _: None):
    if not 1 <= total <= SEASON_CAP:
        raise ValueError(f"總季數必須在 1–{SEASON_CAP}")
    lock = path.with_name(path.name + ".lock")
    with lock.open("x", encoding="utf-8") as handle:
        handle.write(str(os.getpid()))
    try:
        if resume:
            state = json.loads(path.read_text(encoding="utf-8"))
            validate_state(state)
        else:
            if path.exists():
                raise FileExistsError(f"{path} 已存在；要續跑請加 --resume")
            state = cold_start()
        if total < state["done"]:
            raise ValueError("--seasons 是總目標，不可小於已完成季數")
        while state["done"] < total:
            state = advance(state)
            save_state(path, state)
            on_season(state["history"][-1])
        return state
    finally:
        lock.unlink(missing_ok=True)


def summarize(state):
    return {"format": state["format"], "seasons": state["done"], "incumbent": state["incumbent"],
            "promotions": state["promotions"], "screened": len(state["screened"]),
            "tasks": len(state["fixtures"]), "queued": len(state["queued"]),
            "scoring_event_pairs_per_arm": sum(x["event_pairs_per_method"]
                                               for r in state["history"] for x in r["tasks"]),
            "rejected_for_regression": sum(bool(r["lost"]) and not r["promoted"] for r in state["history"]),
            "rejected_without_new_mechanism": sum(not r["lost"] and not r["novel"]
                                                 for r in state["history"] if not r["promoted"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seasons", type=int, required=True, help="總目標季數（不是再加幾季）")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    def progress(row):
        print(f"season {row['season']}: {'promoted' if row['promoted'] else 'retained'}; "
              f"lost={row['lost']}, new mechanisms={len(row['novel'])}", file=sys.stderr, flush=True)

    state = execute(args.checkpoint, args.seasons, args.resume, progress)
    print(json.dumps(summarize(state), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

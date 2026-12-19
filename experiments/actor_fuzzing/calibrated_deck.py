"""Calibrate reference-only deck weights on explicitly public prior rounds."""
import argparse
from collections import defaultdict
from functools import lru_cache
from importlib import import_module
from itertools import product
import json
from pathlib import Path

from goetia import bathin
from . import compare, planner, suffix_deck

# Conservative fallback. The selected public-training weights are loaded
# separately so a frozen candidate does not need access to training labels.
DEFAULT_WEIGHTS = (2, 5, 3, 4, 3)


def prepare(task, decks):
    task = planner._padding(task)
    model = task["model"]
    edges, obs, start = model["edges"], model["observe"], model["start"]
    events = tuple(e for e in task["alphabet"] if e != ".")
    resources = task.get("resources") or {}
    projections = task.get("resource_observations") or {}
    actions = task.get("actions") or {}
    actors = task.get("actors") or {}
    targets = tuple(dict.fromkeys(resources[e] for e in events if resources.get(e) is not None))
    feature_ids = tuple({} for _ in range(4))
    aliases = {s: tuple(t for t in edges if t != s and obs[t] == obs[s]) for s in edges}

    def bit(index, key):
        ids = feature_ids[index]
        return ids.setdefault(key, 1 << len(ids))

    @lru_cache(maxsize=12000)
    def follow(at, tail):
        pending = set(aliases[at])
        for event in tail:
            at = edges[at][event]
            onward, differs = set(), False
            for other in pending:
                nxt = edges[other][event]
                if obs[nxt] != obs[at]:
                    differs = True
                elif nxt != at:
                    onward.add(nxt)
            if differs:
                return actions.get(event, event), resources.get(event)
            pending = onward
            if not pending:
                break
        return None

    def describe(word):
        at, edge, scoped, latent, chain = start, 0, 0, 0, 0
        history = {}
        compact = word.replace(".", "")
        for i, event in enumerate(compact):
            nxt = edges[at][event]
            edge |= bit(0, (at, event))
            target, op = resources.get(event), actions.get(event, event)
            tail = compact[i + 1:i + 5]
            response = follow(nxt, tail)
            if response is not None:
                latent |= bit(2, (at, event, response))
            if target is not None:
                local = projections.get(target)
                ready = local[at] != local[start] if local else target in history
                changed = local[at] != local[nxt] if local else at != nxt
                for peer in targets:
                    if peer == target:
                        continue
                    p = projections.get(peer)
                    peer_active = p[at] != p[start] if p else peer in history
                    if not peer_active:
                        continue
                    effect = p[at] != p[nxt] if p else None
                    key = (target, peer, op, ready, changed, effect,
                           actors.get(event) == history[peer] if peer in history else None)
                    scoped |= bit(1, key)
                    for later in tail:
                        if resources.get(later) == peer:
                            chain |= bit(3, key + (actions.get(later, later),))
                            break
                if changed:
                    history[target] = actors.get(event)
            at = nxt
        return edge, scoped, latent, chain

    pool = dict.fromkeys(word for d in decks for word in d)
    # A limited public-only complement: every reachable state's outgoing
    # operations, followed by a tagged peer operation when one is available.
    # The pool is independent of scores, previous failure strings and names.
    shortest = planner._shortest(model, events, bathin.WIDTH - 2)
    peer_ops = defaultdict(list)
    for e in events:
        if resources.get(e) is not None:
            peer_ops[resources[e]].append(e)
    for at, prefix in shortest.items():
        for e in events:
            target = resources.get(e)
            nxt = edges[at][e]
            word = prefix + e
            pool.setdefault(word.ljust(bathin.WIDTH, "."))
            for peer, options in peer_ops.items():
                if peer != target:
                    later = next((k for k in options if edges[nxt][k] != nxt), options[0])
                    pool.setdefault((word + later).ljust(bathin.WIDTH, "."))
    features = {word: describe(word) for word in pool}
    baseline = (0,) * 4
    for word in decks[0]:
        baseline = tuple(a | b for a, b in zip(baseline, features[word]))
    return features, baseline


def pick(prepared, weights):
    features, baseline = prepared
    if len(weights) != 5 or any(w < 0 for w in weights):
        raise ValueError("require five nonnegative feature weights")
    remain = dict(features)
    selected, covered = [], (0,) * 4
    for _ in range(bathin.SLOTS):
        if not remain:
            remain = dict(features)
        def priority(word):
            novelty = tuple(a & ~b for a, b in zip(remain[word], covered))
            retained = sum((a & b).bit_count() for a, b in zip(novelty[1:], baseline[1:]))
            score = sum(w * mask.bit_count() for w, mask in zip(weights, novelty))
            return score + weights[4] * retained, retained, len(word.rstrip("."))
        word = max(remain, key=priority)
        selected.append(word)
        covered = tuple(a | b for a, b in zip(covered, remain.pop(word)))
    return selected


def plan_task(task, seed, weights=DEFAULT_WEIGHTS):
    padded = planner._padding(task)
    decks = [planner.plan_task(padded, seed), suffix_deck.plan_task(padded, seed)]
    deck = pick(prepare(padded, decks), weights)
    return deck if "." in task["alphabet"] else [w.replace(".", "") for w in deck]


MODES = {8: "behavior", 9: "interaction", 10: "portfolio"}


def train_rows():
    for number, label in MODES.items():
        fixtures = import_module(f".r{number}_holdout", __package__)
        tasks, panels = fixtures.fixtures()
        result_file = Path(__file__).with_name(f"{label}-result.json")
        result = json.loads(result_file.read_text(encoding="utf-8"))
        for row in result["trials"]:
            name = row["workflow"]
            task = planner._padding(tasks[name])
            decks = [row[arm]["deck"] for arm in ("actors", "suffix_deck")]
            prepared = prepare(task, decks)
            variants = [(v["family"], compare.pad(v["model"])) for v in panels[name]]
            hits = {}
            for word in prepared[0]:
                expected = compare.observe(task["model"], word)
                hits[word] = {family for family, mutant in variants
                              if compare.observe(mutant, word) != expected}
                if None in hits[word]:
                    raise ValueError(f"correct control mismatch in calibration: {name}")
            baseline = set.union(set(), *(hits[word] for word in decks[0]))
            if baseline != set(row["actors"]["hits"]):
                raise ValueError(f"recorded R1 result differs during calibration: {name}")
            yield (number, name), row["seed"], prepared, hits, baseline


def calibrate(rows):
    # Finite and disclosed grid: breadth, interaction, latent, follow-up,
    # and soft R1 contrast overlap. No rules depend on workflow labels.
    grid = sorted({DEFAULT_WEIGHTS, *(tuple(w) for w in product(
        (1, 3), (2, 6), (2, 6), (2, 6), (1, 4, 8)
    ))})
    data = {}
    for weights in grid:
        views = []
        for _, _, prepared, hits, baseline in rows:
            tested = set.union(set(), *(hits[word] for word in pick(prepared, weights)))
            views.append((len(tested), len(baseline - tested)))
        data[weights] = views

    def assess(w, indices):
        hits = sum(data[w][i][0] for i in indices)
        lost = sum(data[w][i][1] for i in indices)
        return lost, hits

    def fit(indices):
        return max(grid, key=lambda w: (-assess(w, indices)[0], assess(w, indices)[1],
                   -sum(abs(a - b) for a, b in zip(w, DEFAULT_WEIGHTS))))

    universe = tuple(range(len(rows)))
    winner = fit(universe)
    groups = dict.fromkeys(row[0] for row in rows)
    folds = []
    for group in groups:
        test = tuple(i for i in universe if rows[i][0] == group)
        trained = fit(tuple(i for i in universe if i not in test))
        fold_lost, fold_hits = assess(trained, test)
        folds.append({"round": group[0], "workflow": group[1], "weights": trained,
                      "hits": fold_hits, "R1_lost": fold_lost})
    lost, hits = assess(winner, universe)
    return {"weights": winner, "grid_size": len(grid), "train_hits": hits, "train_R1_lost": lost,
            "default_train": dict(zip(("R1_lost", "hits"), assess(DEFAULT_WEIGHTS, universe))),
            "leave_one_workflow_out": folds}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--train", action="store_true", required=True)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    body = json.dumps(calibrate(list(train_rows())), indent=2) + "\n"
    if args.out:
        args.out.write_text(body, encoding="utf-8")
    print(body, end="")


if __name__ == "__main__":
    main()

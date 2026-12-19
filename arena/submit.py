"""Prepare one arm's deck using the public board and a pinned, clean checkout."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from arena.referee import ARMS, N, WIDTH, fingerprint, public_board, read, require, validate_deck


def main_deck(task, seed):
    # Since main 06c49d9 Solomon plans from the state table with #18 Bathin.
    # Older pins have no goetia.bathin and keep the original generator, so the
    # first two matches still reproduce byte for byte.
    try:
        from goetia import bathin
    except ImportError:
        bathin = None
    if bathin is not None:
        model = task["model"]
        return bathin.plan(model["start"], task["alphabet"], lambda s, e: model["edges"][s][e], seed)
    alphabet = task["alphabet"]
    # Solomon's two generator paths at equal shares of the same trace budget.
    from goetia.hunters.vassago_v3 import generate_inputs
    from hypothesis import given, settings, seed as hypothesis_seed, strategies as st
    deck = []

    @hypothesis_seed(seed)
    @settings(max_examples=N // 2, database=None, deadline=None)
    @given(st.text(alphabet=alphabet, min_size=WIDTH, max_size=WIDTH))
    def collect(trace):
        deck.append(trace)

    collect()
    schema = {"fields": {"trace": {"type": "str", "alphabet": alphabet,
                                   "min_size": WIDTH, "max_size": WIDTH}}}
    deck.extend(row["trace"] for row in generate_inputs(schema, N - len(deck), seed))
    return deck


def valhalla_deck(task, seed):
    from einherjar.forge import profile_one
    from einherjar.transfer import generic
    model, alphabet = task["model"], task["alphabet"]
    # The native generator gets the reference state transitions, not hidden variants.
    # In its emitter use actual state IDs to retain paths that share an observation.
    initial = generic(alphabet, seed)
    deck, _ = profile_one(model["start"], alphabet, lambda s, e: model["edges"][s][e], initial)
    return list(deck)


def git(root, *args):
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True, text=True, timeout=15)
    return p.stdout.strip()


def worker(board, arm, root):
    sys.path.insert(0, str(root))
    decks = {}
    for name, task in board["tasks"].items():
        decks[name] = {}
        for seed in board["seeds"]:
            deck = main_deck(task, seed) if arm == "main" else valhalla_deck(task, seed)
            decks[name][str(seed)] = validate_deck(deck, task["alphabet"])
    return {"arm": arm, "commit": board["pins"][arm], "board": fingerprint(board), "decks": decks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board")
    parser.add_argument("arm", choices=ARMS)
    parser.add_argument("checkout", type=Path)
    args = parser.parse_args()
    try:
        board = public_board(read(args.board))
        root = args.checkout.resolve()
        require(git(root, "rev-parse", "--show-toplevel") == str(root), "checkout must be the repository root")
        require(git(root, "rev-parse", "HEAD") == board["pins"][args.arm], "checkout does not match its frozen SHA")
        require(not git(root, "status", "--porcelain", "--untracked-files=all"), "checkout is not clean")
        print(json.dumps(worker(board, args.arm, root), ensure_ascii=False, indent=2, sort_keys=True))
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()

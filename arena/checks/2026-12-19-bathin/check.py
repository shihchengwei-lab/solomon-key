"""What-if check: score a newer main checkout's decks on already-played boards.

Not a match. The boards were seen before main changed, so this only checks that
the merged generator reproduces the winner, not that it would win unseen tasks.
Usage: PYTHONPATH=. python3 arena/checks/2026-12-19-bathin/check.py <main checkout> <match> <private.json>
"""
import json
from pathlib import Path
import subprocess
import sys

from arena.referee import fingerprint, read, score, validate_deck
from arena import submit

root, match, private_path = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3]
sha = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
clean = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=all"],
                       capture_output=True, text=True, check=True).stdout.strip()
assert not clean, "checkout is not clean"
sys.path.insert(0, str(root))
d = Path("arena/matches") / match
board, private = read(d / "board.json"), read(private_path)
assert fingerprint(private) == read(d / "commitment.json")["private_packet"], "private packet mismatch"
decks = {name: {str(s): validate_deck(submit.main_deck(task, s), task["alphabet"]) for s in board["seeds"]}
         for name, task in board["tasks"].items()}
entry = {"arm": "main", "commit": board["pins"]["main"], "board": fingerprint(board), "decks": decks}
valhalla = read(d / "valhalla-entry.json")
result = score(board, private, [entry, valhalla])
same = all(decks[n][s] == valhalla["decks"][n][s] for n in decks for s in decks[n])
print(json.dumps({"match": match, "main_checkout": sha, "identical_decks": same,
                  "macro_family_recall": result["macro_family_recall"],
                  "false_controls": result["false_controls"], "result": result["result"]},
                 ensure_ascii=False, indent=1, sort_keys=True))

"""量舊瓦沙克（Hypothesis，每條規則 1000 組）在題庫上的分數。只算隨機輸入抓到的，不算範例。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from goetia import vassago  # noqa: E402

BENCH = Path(__file__).resolve().parent.parent / "examples" / "vassago" / "bench"
EX = BENCH.parent.parent


def main(trials=1000):
    rows = []
    for prob in sorted(p.name for p in BENCH.iterdir() if p.is_dir()):
        for f in sorted((BENCH / prob).glob("*.py")):
            kind, name = f.stem.split("__")
            r = vassago.trial(EX / prob / "contract.py", f, trials)
            broken = [x["id"] for x in r.get("rules", []) if not x["ok"]]
            rows.append((prob, kind, name, bool(broken), broken, r.get("load_error")))
    for row in rows:
        print("\t".join(str(x) for x in row))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1000)

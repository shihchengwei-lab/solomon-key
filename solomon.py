#!/usr/bin/env python3
"""所羅門的小鑰匙：契約驅動的 AI 程式碼結界。

  python3 solomon.py grimoire                      列出魔神分工
  python3 solomon.py audit   <契約.py>              凱姆挑毛病（不封印）
  python3 solomon.py seal    <契約.py> [--yes]      所羅門王封印契約
  python3 solomon.py unseal  <契約.py>              解除封印以修改契約
  python3 solomon.py summon  <契約.py> --medium scripted --script <資料夾>
  python3 solomon.py summon  <契約.py> --medium inbox --inbox <資料夾>
  python3 solomon.py summon  <契約.py> --medium claude-cli
"""
import argparse
import sys

from goetia import contract, marbas, seal as seal_mod, summon as summon_mod
from goetia.grimoire import GRIMOIRE, tag


def main():
    ap = argparse.ArgumentParser(description="所羅門的小鑰匙")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("grimoire")
    a = sub.add_parser("audit"); a.add_argument("contract")
    s = sub.add_parser("seal"); s.add_argument("contract"); s.add_argument("--yes", action="store_true")
    s.add_argument("--sealed-by", default="使用者本人")
    u = sub.add_parser("unseal"); u.add_argument("contract")
    m = sub.add_parser("summon"); m.add_argument("contract")
    m.add_argument("--medium", default="scripted", choices=["scripted", "inbox", "claude-cli"])
    m.add_argument("--script"); m.add_argument("--inbox"); m.add_argument("--max-attempts", type=int, default=5)
    m.add_argument("--trials", type=int, default=1000)
    args = ap.parse_args()
    if args.cmd in ("audit", "seal"):
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (4 * 1024 ** 3, 4 * 1024 ** 3))

    if args.cmd == "grimoire":
        for key, d in GRIMOIRE.items():
            print(f"{tag(key)}\n   傳說：{d['lore']}\n   職責：{d['role']}\n")
    elif args.cmd == "audit":
        mod = contract.load(args.contract)
        seal_mod.show(mod)
        sys.exit(0 if seal_mod.report_audit(mod) else 1)
    elif args.cmd == "seal":
        sys.exit(0 if seal_mod.seal(args.contract, args.yes, args.sealed_by) else 1)
    elif args.cmd == "unseal":
        seal_mod.unseal(args.contract)
    elif args.cmd == "summon":
        medium = marbas.make_medium(args.medium, args.script, args.inbox)
        code = summon_mod.summon(args.contract, medium, args.max_attempts, args.trials)
        sys.exit(0 if code else 1)


if __name__ == "__main__":
    main()

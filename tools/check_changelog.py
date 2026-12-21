#!/usr/bin/env python3
"""Fail when shipped code changes without a changelog entry.

    python tools/check_changelog.py <base-commit> <head-commit>

A commit message containing [skip changelog] waives the check for its range.
"""
import subprocess
import sys

SHIPPED = ("goetia/", "solomon.py", "solomon_mcp.py", "pyproject.toml", "requirements.txt")
UNSHIPPED = ("goetia/hunters/archive/",)
WAIVER = "[skip changelog]"


def missing(changed, messages):
    """Return the shipped files that changed without CHANGELOG.md, unless waived."""
    if "CHANGELOG.md" in changed or WAIVER in messages:
        return []
    return sorted(f for f in changed if f.startswith(SHIPPED) and not f.startswith(UNSHIPPED))


def _git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def main():
    base, head = sys.argv[1:3]
    if not base.strip("0"):
        print("No base commit to compare with; nothing to check.")
        return 0
    changed = _git("diff", "--name-only", base, head).splitlines()
    files = missing(changed, _git("log", "--format=%B", f"{base}..{head}"))
    if not files:
        return 0
    print("Shipped code changed without a CHANGELOG.md entry:")
    for name in files:
        print(f"  {name}")
    print(f"Add an entry under Unreleased, or put {WAIVER} in a commit message when no user-visible behavior changed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Fail when a file holds something private. Usage: scan_private.py [--staged | FILE...]

Built-in patterns catch emails, home paths, keys and ticket ids. Your own terms (employers,
products, people) go in ~/.config/harness/private-terms.txt, one per line, never in this repository.
"""
import os
import re
import subprocess
import sys

TERMS = os.path.expanduser(os.environ.get("HARNESS_PRIVATE_TERMS", "~/.config/harness/private-terms.txt"))
PATTERNS = {
    "email": r"[\w.+-]+@(?!users\.noreply\.github\.com|example\.)[\w-]+\.[a-z]{2,}",
    "home path": r"/(?:Users|home)/(?!you\b|<)[\w.-]+",
    "key": r"(?:gh[pousr]_|github_pat_|sk-|AKIA|xox[abpr]-)[\w-]{12,}|BEGIN [A-Z ]*PRIVATE KEY",
    "ticket id": r"\b(?!UTF-|SHA-|ISO-|RFC-|AC-)[A-Z]{2,6}-\d{1,6}\b",
}


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def main(args):
    if not os.path.exists(TERMS):
        print(f"No private terms file at {TERMS}. Create it before you commit.")
        return 2
    with open(TERMS, encoding="utf-8") as f:
        terms = [t.strip() for t in f if t.strip() and not t.startswith("#")]
    if not terms:
        print(f"{TERMS} is empty.")
        return 2
    rules = [(name, re.compile(p)) for name, p in PATTERNS.items()]
    rules.append(("private term", re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, terms)) + r")(?!\w)", re.I)))

    if args == ["--staged"]:
        names = git("diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR").decode().split("\0")
        files = [(n, git("show", ":" + n)) for n in names if n]
    else:
        names = args or [n for n in git("ls-files", "-z", "-co", "--exclude-standard").decode().split("\0") if n]
        files = []
        for n in names:
            with open(n, "rb") as f:
                files.append((n, f.read()))

    found = 0
    for name, data in files:
        lines = [(0, name)] + list(enumerate(data.decode("utf-8", "replace").splitlines(), 1))
        for number, line in lines:
            for rule, pattern in rules:
                if pattern.search(line):
                    print(f"{name}:{number}: {rule}")
                    found += 1
    print(f"{len(files)} files, {found} problems")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

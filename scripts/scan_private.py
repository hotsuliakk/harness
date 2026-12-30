#!/usr/bin/env python3
"""Fail when text holds something private. Usage: scan_private.py [--staged | --push REMOTE | FILE...]

--staged reads what is about to be committed. --push reads the lines git gives to a pre-push hook and
checks branch and tag names, messages, author emails and files of every commit REMOTE does not have. A FILE can also be a
commit message or the text of a pull request. Without arguments it checks the whole repository.

Built-in patterns catch emails, home paths, keys and ticket ids. Your own terms (employers,
products, people) go in ~/.config/harness/private-terms.txt, one per line, never in this repository.
"""
import os
import re
import subprocess
import sys

TERMS = os.path.expanduser(os.environ.get("HARNESS_PRIVATE_TERMS", "~/.config/harness/private-terms.txt"))
PATTERNS = {
    "email": r"\b(?!noreply@(?:anthropic|github)\.com)[\w.+-]+@(?!users\.noreply\.github\.com|example\.)[\w-]+\.[a-z]{2,}",
    "home path": r"/(?:Users|home)/(?!you\b|<)[\w.-]+",
    "key": r"(?<![A-Za-z0-9])(?:gh[pousr]_|github_pat_|sk-|AKIA|xox[abpr]-)[\w-]{12,}|BEGIN [A-Z ]*PRIVATE KEY",
    "ticket id": r"\b(?!UTF-|SHA-|ISO-|RFC-|AC-)[A-Z]{2,6}-\d{1,6}\b",
}


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def outgoing(updates, remote):
    """(name, content) of everything that a push would publish for the first time."""
    for line in updates:
        _, commit, target, _ = line.split()
        if not commit.strip("0"):  # the push deletes a branch
            continue
        yield "branch or tag name", target.encode()
        if git("cat-file", "-t", commit).strip() == b"tag":
            yield "tag message", git("cat-file", "tag", commit).partition(b"\n\n")[2]
        for new in git("rev-list", commit, "--not", f"--remotes={remote}").decode().split():
            yield f"{new[:8]} emails", git("log", "-1", "--format=%ae%n%ce", new)
            yield f"{new[:8]} message", git("log", "-1", "--format=%B", new)
            changed = git("diff-tree", "-r", "-m", "--root", "--no-commit-id", "--name-only", "-z", "--diff-filter=ACMRT", new)
            for name in sorted(set(changed.decode().split("\0")) - {""}):
                yield f"{new[:8]}:{name}", git("show", f"{new}:{name}")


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
    # "Acme Corp" must also match acme-corp, acme_corp and a name broken over two lines.
    spelled = "|".join(r"[\s_-]+".join(map(re.escape, re.split(r"[\s_-]+", t))) for t in terms)
    rules.append(("private term", re.compile(rf"(?<![^\W_])(?:{spelled})(?![^\W_])", re.I)))

    if args == ["--staged"]:
        names = git("diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR").decode().split("\0")
        files = [(n, git("show", ":" + n)) for n in names if n]
    elif args[:1] == ["--push"] and len(args) == 2:
        files = list(outgoing(sys.stdin, args[1]))
    else:
        names = args or [n for n in git("ls-files", "-z", "-co", "--exclude-standard").decode().split("\0") if n]
        files = []
        for n in names:
            with open(n, "rb") as f:  # git names the message file by its full path, which is not published
                files.append((os.path.basename(n) if os.path.isabs(n) else n, f.read()))

    found = 0
    for name, data in files:
        text = data.decode("utf-8", "replace")
        for rule, pattern in rules:
            lines = {text.count("\n", 0, match.start()) + 1 for match in pattern.finditer(text)}
            for number in ([0] if pattern.search(name) else []) + sorted(lines):
                print(f"{name}:{number}: {rule}")
                found += 1
    print(f"{len(files)} texts, {found} problems")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

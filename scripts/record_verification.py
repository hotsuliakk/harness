#!/usr/bin/env python3
"""Record a verdict for HEAD inside the git folder, where it cannot be committed.

record_verification.py VERDICT LEVEL NOTE
VERDICT: PASS, NEEDS_HUMAN, FAIL, BLOCKED, or, only when the user said so,
ACCEPTED (open defects, named in NOTE) or SKIPPED (the user's reason in NOTE).
"""
import datetime
import json
import os
import subprocess
import sys

VERDICTS = {"PASS", "NEEDS_HUMAN", "FAIL", "BLOCKED", "ACCEPTED", "SKIPPED"}


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def main(args):
    if len(args) != 3 or args[0] not in VERDICTS or args[1] not in {"L0", "L1", "L2", "L3"} or not args[2].strip():
        print(__doc__)
        return 2
    if git("status", "--porcelain", "--untracked-files=no"):
        print("There are uncommitted changes, so the verdict would not describe HEAD. Commit first.")
        return 1
    head = git("rev-parse", "HEAD")
    folder = os.path.join(git("rev-parse", "--git-common-dir"), "verification")
    os.makedirs(folder, exist_ok=True)
    record = {"commit": head, "verdict": args[0], "level": args[1], "note": args[2],
              "time": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
    with open(os.path.join(folder, f"{head}.json"), "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
    print(f"{args[0]} recorded for {head[:8]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

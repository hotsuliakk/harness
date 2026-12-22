#!/usr/bin/env python3
"""PreToolUse hook for Bash. A guardrail against forgetting, not a security boundary.

1. The code-reviewer agent may not change the repository or read the author's reasoning.
2. In a repository with `git config harness.requireVerification true`, a push or a new pull
   request needs a verification record for HEAD (scripts/record_verification.py).
"""
import json
import os
import re
import subprocess
import sys

START = r"(?:^|[;&|(\n])\s*(?:(?:then|do|else)\s+)?(?:(?:\w+=\S*|env|command|sudo)\s+)*"
GIT = START + r"git((?:\s+(?:-[Cc]\s+(?:\"[^\"]*\"|'[^']*'|\S+)|--?[\w-]+(?:=\S+)?))*)\s+([a-z][\w-]*)"
GIT_READS = {"diff", "grep", "status", "rev-parse", "ls-files", "ls-tree", "merge-base", "cat-file"}
WRITES = START + r"(rm|mv|gh|gh-axi|(?:sed|perl)\s+(?:-\S+\s+)*-\w*i|(?:npm|pnpm|yarn|pip3?|poetry|uv|brew)\s+(?:install|add|remove|i|ci|update)\b)(?=\s|$)"
PULL_REQUEST = START + r"gh(?:-axi)?\s+pr\s+create\b"
OPEN = {"PASS", "NEEDS_HUMAN", "ACCEPTED", "SKIPPED"}


def git(folder, *args):
    done = subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None


def reviewer_problem(command):
    for match in re.finditer(GIT, command):
        if match.group(2) not in GIT_READS:
            return f"git {match.group(2)} is not available to the reviewer."
    match = re.search(WRITES, command)
    return f"'{match.group(1)}' is not available to the reviewer." if match else None


def push_folder(command, cwd):
    """The folder that a push or a pull request runs in, or None when there is neither."""
    pushes = [m for m in re.finditer(GIT, command) if m.group(2) == "push"]
    pushes += list(re.finditer(PULL_REQUEST, command))
    if not pushes:
        return None
    first = min(pushes, key=lambda m: m.start())
    folder = cwd
    for match in re.finditer(START + r"cd\s+(\"[^\"]*\"|'[^']*'|[^\s;&|)]+)", command[: first.start() + 1]):
        folder = os.path.join(folder, os.path.expanduser(match.group(1).strip("\"'")))
    chosen = re.search(r"-C\s+(\"[^\"]*\"|'[^']*'|\S+)", first.group(1) or "") if first.re.groups else None
    if chosen:
        folder = os.path.join(folder, os.path.expanduser(chosen.group(1).strip("\"'")))
    return folder if os.path.isdir(folder) else cwd


def push_problem(command, cwd):
    folder = push_folder(command, cwd)
    if not folder or git(folder, "config", "--bool", "harness.requireVerification") != "true":
        return None
    head = git(folder, "rev-parse", "HEAD")
    common = os.path.join(folder, git(folder, "rev-parse", "--git-common-dir") or ".git")
    try:
        with open(os.path.join(common, "verification", f"{head}.json"), encoding="utf-8") as f:
            verdict = json.load(f)["verdict"]
    except (OSError, ValueError, KeyError):
        verdict = None
    if verdict in OPEN:
        return None
    state = f"the verdict is {verdict}" if verdict else "there is no verification record"
    return (f"Push held: {state} for {(head or 'HEAD')[:8]}. Run the verify skill and record its verdict, "
            "or ask the user whether to skip it.")


def main():
    event = json.load(sys.stdin)
    command = (event.get("tool_input") or {}).get("command") or ""
    reviewer = (event.get("agent_type") or "").split(":")[-1] == "code-reviewer"
    problem = reviewer_problem(command) if reviewer else push_problem(command, event.get("cwd") or os.getcwd())
    if problem:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": problem,
        }}))


if __name__ == "__main__":
    main()

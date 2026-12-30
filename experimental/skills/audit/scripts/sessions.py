#!/usr/bin/env python3
"""Print what a person typed to coding agents in one folder, oldest session first.

sessions.py FOLDER [--since YYYY-MM-DD]

Reads the local history of Claude Code and Codex, compressed files too, and keeps only sessions
started in FOLDER or below it. Each session begins with "##", the agent, its start, its folder
and the path of the full transcript. Long messages are cut in the middle, with a mark.
Messages from subagents, scripts and the tools themselves are left out. Times are UTC.
Counts, and everything that could not be read, go to stderr.
"""
import argparse
import collections
import datetime
import functools
import glob
import json
import os
import re
import subprocess
import sys

HEAD, TAIL = 700, 300
damaged = collections.Counter()  # lines per file that are not valid JSON
NOT_TYPED = ("<local-command", "<task-notification", "<agent-message", "<environment_context", "<user_instructions",
             "<bash-stdout", "<bash-stderr", "[Request interrupted by user",
             "/clear", "/model", "/effort", "# AGENTS.md instructions", "Another Claude session sent", "This session is being continued from")


def records_of(path):
    """Records that can hold a typed message or the folder. Most lines hold neither and are not parsed."""
    if path.endswith(".zst"):
        data = subprocess.run(["zstd", "-dcq", path], capture_output=True, check=True).stdout
    else:
        with open(path, "rb") as f:
            data = f.read()
    placed = False
    for line in data.split(b"\n"):
        if not (b'"user"' in line or b"UserMessage" in line or b"queue-operation" in line or b"session_meta" in line
                or (not placed and b'"cwd"' in line)):
            continue
        placed = placed or b'"cwd"' in line
        try:
            record = json.loads(line.decode("utf-8", "replace"))
        except ValueError:
            damaged[path] += 1
            continue
        if isinstance(record, dict):
            yield record


def text_of(content):
    if isinstance(content, str):
        return content
    parts = [p for p in content or [] if isinstance(p, dict)]
    return "\n".join(p.get("text") or ("[image]" if "image" in str(p.get("type")) else "") for p in parts)


def typed(text):
    """The part of a message that a person wrote, or an empty string."""
    text = re.sub(r"<system-reminder>.*?</system-reminder>", "", text, flags=re.S).strip()
    command = re.search(r"<command-name>(.*?)</command-name>", text)
    if command:
        words = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
        text = f"{command.group(1)} {words.group(1) if words else ''}".strip()
    return "" if text.startswith(NOT_TYPED) else text


def claude(path):
    """(folder, messages). A message sent while the agent worked may exist only in the queue."""
    folder, sent, queued, scripted, manual = None, [], [], False, False
    for r in records_of(path):
        folder = folder or r.get("cwd")
        when = r.get("timestamp") or ""
        if r.get("type") == "queue-operation" and r.get("operation") == "enqueue":
            queued.append((when, typed(text_of(r.get("content")))))
        elif r.get("type") == "user" and not r.get("isSidechain") and not r.get("isMeta"):
            origin = r.get("origin")
            kind = origin.get("kind") if isinstance(origin, dict) else origin
            if str(r.get("entrypoint")).startswith("sdk"):
                scripted = True
            elif kind in (None, "human"):
                manual = True
                sent.append((when, typed(text_of((r.get("message") or {}).get("content")))))
    if scripted and not manual:
        return None, []
    seen = collections.Counter(text for _, text in sent)
    for when, text in queued:
        if seen[text]:
            seen[text] -= 1
        else:
            sent.append((when, text))
    return folder, sent


def codex(path):
    """(folder, messages). Old files hold bare messages without a time; the file name has the start."""
    folder, new, old = None, [], []
    started = re.search(r"(\d{4}-\d\d-\d\dT\d\d-\d\d)", os.path.basename(path))
    start = re.sub(r"T(\d\d)-", r"T\1:", started.group(1)) if started else ""
    for r in records_of(path):
        body = r.get("payload") if isinstance(r.get("payload"), dict) else {}
        if r.get("type") == "session_meta":
            source = body.get("source")
            if source == "exec" or (isinstance(source, dict) and "subagent" in source):
                return None, []
            folder = folder or body.get("cwd")
        item = body.get("item") if isinstance(body.get("item"), dict) else {}
        if body.get("type") == "item_completed" and item.get("type") == "UserMessage":
            new.append((r.get("timestamp") or start, typed(text_of(item.get("content")))))
        elif r.get("type") == "message" and r.get("role") == "user":
            text = text_of(r.get("content"))
            place = re.search(r"<cwd>(.*?)</cwd>", text)
            folder = folder or (place and place.group(1))
            old.append((start, typed(text)))
    return folder, new or old


@functools.lru_cache(maxsize=None)
def inside(folder, top):
    """Compares the folders themselves, not their spelling. A deleted folder is judged by its parents."""
    if folder == top or (os.path.exists(folder) and os.path.samefile(folder, top)):
        return True
    parent = os.path.dirname(folder)
    return parent != folder and inside(parent, top)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--since", default="", metavar="YYYY-MM-DD")
    args = parser.parse_args()
    if args.since and not re.fullmatch(r"\d{4}-\d\d-\d\d", args.since):
        parser.error("--since needs YYYY-MM-DD")
    if not os.path.isdir(args.folder):
        parser.error(f"no such folder: {args.folder}")
    top = os.path.realpath(args.folder)

    claude_home = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    codex_home = os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")
    files = [("claude", claude, p) for p in glob.glob(f"{claude_home}/projects/*/*.jsonl")]
    files += [("codex", codex, p) for d in ("sessions", "archived_sessions")
              for p in glob.glob(f"{codex_home}/{d}/**/*.jsonl*", recursive=True)]
    # A file last written before the first day holds nothing newer; one day is spare for time zones.
    first = datetime.datetime.fromisoformat(args.since).astimezone(datetime.timezone.utc) if args.since else None
    since, oldest = (first.isoformat()[:16], first.timestamp() - 86400) if first else ("", 0)
    files = [f for f in files if os.path.getmtime(f[2]) >= oldest]
    sessions, unread, homeless, silent = [], [], 0, 0
    for agent, read, path in files:
        try:
            folder, messages = read(path)
        except (OSError, subprocess.CalledProcessError) as error:
            unread.append(f"{path}: {error}")
            continue
        messages = [m for m in messages if m[1]]
        silent += bool(folder and not messages and inside(os.path.realpath(folder), top))
        messages = sorted(m for m in messages if m[0] >= since)
        if messages and not folder:
            homeless += 1
        elif messages and inside(os.path.realpath(folder), top):
            sessions.append((messages[0][0], agent, folder, path, messages))

    seen, counts = set(), collections.Counter()
    for start, agent, folder, path, messages in sorted(sessions):
        fresh = [m for m in messages if m not in seen]  # a resumed session repeats the old one
        seen.update(fresh)
        if not fresh:
            continue
        counts[agent + " sessions"] += 1
        counts[agent + " messages"] += len(fresh)
        print(f"\n## {agent} {fresh[0][0][:16]} {folder}\n{path}")
        for when, text in fresh:
            if len(text) > HEAD + TAIL + 100:
                text = f"{text[:HEAD]} [... {len(text) - HEAD - TAIL} characters cut ...] {text[-TAIL:]}"
            print(f"{when[:16]}> {text}")
    print(", ".join(f"{n} {name}" for name, n in sorted(counts.items())) or "Nothing found", file=sys.stderr)
    if homeless:
        print(f"{homeless} sessions name no folder and were left out", file=sys.stderr)
    if silent:
        print(f"{silent} sessions in this folder hold no typed message", file=sys.stderr)
    if damaged:
        print(f"{sum(damaged.values())} damaged lines skipped in {len(damaged)} files", file=sys.stderr)
    for line in unread:
        print(f"not read: {line}", file=sys.stderr)
    return 1 if unread else 0


if __name__ == "__main__":
    sys.exit(main())

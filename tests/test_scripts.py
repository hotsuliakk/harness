import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")


def run(script, *args, cwd=None, stdin="", env=None):
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args], cwd=cwd, input=stdin,
                          capture_output=True, text=True, env={**os.environ, **(env or {})})


class Repo(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.top = os.path.realpath(temp.name)
        self.repo = os.path.join(self.top, "a repo")
        os.mkdir(self.repo)
        self.git("init", "-q")
        self.git("config", "core.hooksPath", "/dev/null")
        self.commit("one")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                       cwd=self.repo, check=True, capture_output=True)

    def commit(self, text):
        with open(os.path.join(self.repo, "f"), "w") as f:
            f.write(text)
        self.git("add", "f")
        self.git("commit", "-qm", text)

    def denied(self, command, agent=None, cwd=None):
        event = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd or self.repo}
        if agent:
            event["agent_type"] = agent
        done = run("guard.py", stdin=json.dumps(event))
        self.assertEqual(done.returncode, 0, done.stderr)
        return bool(done.stdout) and json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


class PushGate(Repo):
    def test_off_by_default(self):
        self.assertFalse(self.denied("git push"))

    def test_needs_a_record_for_this_commit(self):
        self.git("config", "harness.requireVerification", "true")
        for command in ("git push", "git add f && git push -u origin x", "gh pr create --fill", "git -c a=b push"):
            self.assertTrue(self.denied(command), command)
        self.assertEqual(run("record_verification.py", "PASS", "L1", "ok", cwd=self.repo).returncode, 0)
        self.assertFalse(self.denied("git push"))
        self.commit("two")
        self.assertTrue(self.denied("git push"))

    def test_verdicts(self):
        self.git("config", "harness.requireVerification", "true")
        for verdict, held in (("FAIL", True), ("BLOCKED", True), ("NEEDS_HUMAN", False), ("ACCEPTED", False), ("SKIPPED", False)):
            run("record_verification.py", verdict, "L2", "why", cwd=self.repo)
            self.assertEqual(self.denied("git push"), held, verdict)

    def test_finds_the_folder_and_shares_records_with_worktrees(self):
        self.git("config", "harness.requireVerification", "true")
        self.assertTrue(self.denied(f"cd '{self.repo}' && git push", cwd=self.top))
        self.assertTrue(self.denied(f'git -C "{self.repo}" push', cwd=self.top))
        run("record_verification.py", "PASS", "L1", "ok", cwd=self.repo)
        tree = os.path.join(self.top, "tree")
        self.git("worktree", "add", "-q", tree, "-b", "other")
        self.assertFalse(self.denied("git push", cwd=tree))

    def test_ignores_other_commands(self):
        self.git("config", "harness.requireVerification", "true")
        for command in ("git status", "git commit -m 'then git push'", "echo git push", "git stash push"):
            self.assertFalse(self.denied(command), command)

    def test_no_record_for_uncommitted_changes(self):
        with open(os.path.join(self.repo, "f"), "w") as f:
            f.write("changed")
        self.assertEqual(run("record_verification.py", "PASS", "L1", "ok", cwd=self.repo).returncode, 1)


class Reviewer(Repo):
    def test_is_read_only(self):
        for agent in ("code-reviewer", "harness:code-reviewer"):
            for command in ("git commit -m x", "cd a && git checkout .", "git -C /x stash", "git log -3", "rm -rf x",
                            "sed -i '' s/a/b/ f", "gh pr view 1", "npm install x"):
                self.assertTrue(self.denied(command, agent), command)
            for command in ("git diff main...HEAD", "git grep -n rm", "npm test", "pytest -q tests", "sed -n 1,5p f"):
                self.assertFalse(self.denied(command, agent), command)

    def test_others_are_free(self):
        self.assertFalse(self.denied("git commit -m x"))
        self.assertFalse(self.denied("rm x", "general-purpose"))


class Scan(Repo):
    def scan(self, text, terms="Acme Corp\n"):
        path, words = os.path.join(self.repo, "note.md"), os.path.join(self.top, "terms")
        for name, content in ((path, text), (words, terms)):
            with open(name, "w") as f:
                f.write(content)
        self.git("add", "note.md")
        return run("scan_private.py", "--staged", cwd=self.repo, env={"HARNESS_PRIVATE_TERMS": words}).returncode

    def test_finds_private_text(self):
        for text in ("for acme corp", "mail a.b@" + "corp.io", "see /Users/" + "someone/x", "fix ABC-" + "123", "ghp_" + "a" * 20, "KEY=s" + "k-" + "a" * 20,
                     "see acme-corp", "acme_corp_login", "for Acme\nCorp", "noreply@" + "corp.io"):
            self.assertEqual(self.scan(text), 1, text)

    def test_passes_clean_text(self):
        self.assertEqual(self.scan("Use UTF-8 and check the contract. A task-notification is no key."), 0)

    def test_refuses_without_terms(self):
        self.assertEqual(self.scan("clean", terms=""), 2)


    def test_commit_message(self):
        os.mkdir(os.path.join(self.top, "acme corp"))  # the path of the message file is not published
        path, words = os.path.join(self.top, "acme corp", "message"), os.path.join(self.top, "terms")
        for text, code in (("Fix it for Acme Corp", 1), ("Fix it\n\nCo-Authored-By: A <noreply@github.com>", 0)):
            for name, content in ((path, text), (words, "Acme Corp\n")):
                with open(name, "w") as f:
                    f.write(content)
            self.assertEqual(run("scan_private.py", path, cwd=self.repo, env={"HARNESS_PRIVATE_TERMS": words}).returncode, code)

    def push(self, branch="main", what="HEAD"):
        words = os.path.join(self.top, "terms")
        with open(words, "w") as f:
            f.write("acme\n")
        head = subprocess.run(["git", "rev-parse", what], cwd=self.repo, capture_output=True, text=True).stdout.strip()
        done = run("scan_private.py", "--push", "origin", cwd=self.repo, env={"HARNESS_PRIVATE_TERMS": words},
                   stdin=f"refs/heads/x {head} refs/heads/{branch} {'0' * 40}\n")
        return done.returncode, done.stdout

    def test_push(self):
        self.assertEqual(self.push()[0], 0)
        self.assertEqual(self.push("fix-acme-login")[0], 1)
        self.commit("for acme")
        self.commit("clean again")
        code, out = self.push()
        self.assertEqual(code, 1)
        self.assertIn("message:1", out)  # both the message and the file of the older commit
        self.assertIn(":f:1", out)
        self.git("update-ref", "refs/remotes/private/main", "HEAD")
        self.assertEqual(self.push()[0], 1)  # another remote has it, this one does not
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.assertEqual(self.push()[0], 0)

    def test_push_checks_emails_and_tags(self):
        self.git("tag", "-a", "v1", "-m", "for acme")
        self.assertEqual(self.push("v1", "v1")[0], 1)
        self.assertEqual(self.push()[0], 0)
        self.git("commit", "--allow-empty", "-qm", "fine", "--author", "A <a@" + "corp.io>")
        self.assertEqual(self.push()[0], 1)

    def test_deleting_a_branch_is_free(self):
        line = f"(delete) {'0' * 40} refs/heads/acme {'1' * 40}\n"
        words = os.path.join(self.top, "terms")
        with open(words, "w") as f:
            f.write("acme\n")
        self.assertEqual(run("scan_private.py", "--push", "origin", cwd=self.repo, stdin=line, env={"HARNESS_PRIVATE_TERMS": words}).returncode, 0)


class Sessions(unittest.TestCase):
    SCRIPT = os.path.join(ROOT, "experimental", "skills", "audit", "scripts", "sessions.py")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = os.path.realpath(temp.name)
        self.work = os.path.join(self.home, "work")
        os.makedirs(os.path.join(self.work, "app"))
        os.makedirs(self.work + "-other")

    def write(self, path, *records):
        path = os.path.join(self.home, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write("\n".join(r if isinstance(r, str) else json.dumps(r) for r in records))

    def claude(self, name, *records, folder=None):
        self.write(f".claude/projects/p/{name}.jsonl", *({"cwd": folder or self.work, **r} for r in records))

    def said(self, text, when="2026-02-02T10:00:00Z", **more):
        return {"type": "user", "timestamp": when, "message": {"content": text}, **more}

    def read(self, *args, code=0):
        done = run(self.SCRIPT, *(args or (self.work,)), env={"HOME": self.home, "CLAUDE_CONFIG_DIR": "", "CODEX_HOME": ""})
        self.assertEqual(done.returncode, code, done.stderr)
        return done.stdout + done.stderr

    def test_only_this_folder(self):
        self.claude("a", self.said("mine"))
        self.claude("b", self.said("nested"), folder=os.path.join(self.work, "app"))
        self.claude("c", self.said("foreign"), folder=self.work + "-other")
        out = self.read()
        self.assertIn("mine", out)
        self.assertIn("nested", out)
        self.assertNotIn("foreign", out)

    def test_only_what_a_person_typed(self):
        self.claude("a", self.said("typed"), self.said("from a subagent", isSidechain=True), self.said("from a script", entrypoint="sdk-cli"),
                    self.said("<task-notification>done"), self.said("notice", origin={"kind": "task-notification"}),
                    self.said("<command-name>/verify</command-name><command-args>it</command-args>"), self.said("early", when="2026-01-01T00:00:00Z"))
        out = self.read(self.work, "--since", "2026-02-01")
        self.assertIn("typed", out)
        self.assertIn("/verify it", out)
        self.assertIn("2 claude messages", out)
        self.claude("script", self.said("run", entrypoint="sdk-cli"),
                    {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-02-02T10:00:00Z", "content": "run"})
        self.assertIn("2 claude messages", self.read(self.work, "--since", "2026-02-01"))

    def test_queued_and_resumed_messages_count_once(self):
        queued = [{"type": "queue-operation", "operation": "enqueue", "timestamp": f"2026-02-02T10:0{n}:00Z", "content": text}
                  for n, text in enumerate(("yes", "only queued", "yes"))]
        self.claude("a", self.said("yes"), *queued)
        self.claude("b", self.said("yes"), self.said("next"))
        self.assertIn("4 claude messages", self.read())  # yes, only queued, the second yes, next

    def test_codex_layouts(self):
        item = {"type": "event_msg", "timestamp": "2026-02-02T10:00:00Z",
                "payload": {"type": "item_completed", "item": {"type": "UserMessage", "content": [{"type": "text", "text": "new layout"}]}}}
        meta = {"type": "session_meta", "payload": {"cwd": self.work, "source": "cli"}}
        helper = {"type": "session_meta", "payload": {"cwd": self.work, "source": {"subagent": "review"}}}
        bare = [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": t}]}
                for t in (f"<environment_context><cwd>{self.work}</cwd></environment_context>", "old layout")]
        self.write(".codex/sessions/2026/02/02/rollout-2026-02-02T10-00-00-a.jsonl", meta, item)
        self.write(".codex/sessions/2026/02/02/rollout-2026-02-02T10-00-00-b.jsonl", helper, item)
        self.write(".codex/sessions/2025/08/25/rollout-2025-08-25T15-16-06-c.jsonl", *bare)
        out = self.read()
        self.assertIn("2 codex messages", out)
        self.assertIn("2025-08-25T15:16> old layout", out)

    def test_a_link_to_the_folder_is_the_folder(self):
        self.claude("a", self.said("mine"), folder=os.path.join(self.work, "deleted", "tree"))
        link = os.path.join(self.home, "link")
        os.symlink(self.work, link)
        self.assertIn("mine", self.read(link))

    def test_counts_what_it_skipped(self):
        self.claude("a", {"type": "user", "message": {"content": ""}})
        self.write(".claude/projects/p/b.jsonl", json.dumps({"cwd": self.work, **self.said("fine")}), '{"type": "user", broken')
        out = self.read()
        self.assertIn("1 sessions in this folder hold no typed message", out)
        self.assertIn("1 damaged lines", out)

    def test_says_what_it_could_not_read(self):
        self.write(".codex/sessions/2026/02/02/rollout-2026-02-02T10-00-00-a.jsonl.zst", "not compressed")
        self.assertIn("not read:", self.read(code=1))

    def test_refuses_a_wrong_folder_or_date(self):
        self.read(os.path.join(self.home, "missing"), code=2)
        self.read(self.work, "--since", "yesterday", code=2)


class Skills(unittest.TestCase):
    def test_stay_short(self):
        for skills in (os.path.join(ROOT, "skills"), os.path.join(ROOT, "experimental", "skills")):
            for name in os.listdir(skills):
                with open(os.path.join(skills, name, "SKILL.md"), encoding="utf-8") as f:
                    body = f.read().split("---", 2)[2]
                self.assertLessEqual(len(body.split()), 900, name)


if __name__ == "__main__":
    unittest.main()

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
        for text in ("for acme corp", "mail a.b@" + "corp.io", "see /Users/" + "someone/x", "fix ABC-" + "123", "ghp_" + "a" * 20):
            self.assertEqual(self.scan(text), 1, text)

    def test_passes_clean_text(self):
        self.assertEqual(self.scan("Use UTF-8 and check the contract."), 0)

    def test_refuses_without_terms(self):
        self.assertEqual(self.scan("clean", terms=""), 2)


class Skills(unittest.TestCase):
    def test_stay_short(self):
        for skills in (os.path.join(ROOT, "skills"), os.path.join(ROOT, "experimental", "skills")):
            for name in os.listdir(skills):
                with open(os.path.join(skills, name, "SKILL.md"), encoding="utf-8") as f:
                    body = f.read().split("---", 2)[2]
                self.assertLessEqual(len(body.split()), 700, name)


if __name__ == "__main__":
    unittest.main()

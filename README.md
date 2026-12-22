# skills

Engineering skills for coding agents. Independent checks, evidence over claims, and a human decides.

| Skill | Use |
|---|---|
| `/skills:verify` | Contract first, checks by risk, independent review and QA, bounded repairs, a verdict |
| `/skills:council` | Three independent perspectives on a decision, with dissent and a test that settles it |
| `/skills:design-guardrails` | Deep-module checks when an interface is designed or reviewed |
| `/skills:retro` | Compares what verification caught with what people found, and proposes changes |

Agents: `code-reviewer`, `browser-qa` (needs a Playwright MCP server named `playwright` for UI work), `council-member`.

## Install

```sh
claude plugin marketplace add hotsuliakk/skills
claude plugin install skills@hotsuliakk
```

Remove other copies of these skills and agents from a project first, or two versions compete.

**Codex:** copy `skills/*` to `.agents/skills/` and `codex/agents/*` to `.codex/agents/` of a project. Hooks do not run there, and `${CLAUDE_PLUGIN_ROOT}` in `verify` must be replaced with the path of this repository.

## Hooks

- **Push gate, off by default.** `git config skills.requireVerification true` turns it on for one repository. Then `git push` and `gh pr create` need a verification record for HEAD. Records are in the git folder, so they are never committed.
- **Read-only reviewer.** `code-reviewer` may not run git commands that write, `git log`, `gh`, `rm`, `mv`, in-place edits or package installs.

Both stop mistakes, not a determined agent: a script can still write a file. That is why `verify` also compares the worktree before and after a review.

## Changing a rule

A rule must be true for an unrelated project in another language, and rest on two independent cases or one serious one. Agents propose; a person approves. Prefer rewording or removing a rule to adding one. Project rules belong in that project.

```sh
git config core.hooksPath .githooks          # scan each commit for private text
$EDITOR ~/.config/skills/private-terms.txt   # your own terms, one per line, never in this repository
python3 tests/test_scripts.py
claude plugin validate .
```

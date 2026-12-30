<div align="center">

# harness

**The model brings the knowledge. The harness brings the discipline.**

A small set of engineering practices for coding agents.

![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-D97757?style=flat-square) ![Built for capable models](https://img.shields.io/badge/built_for-capable_models-1f2937?style=flat-square) [![MIT license](https://img.shields.io/badge/license-MIT-1f2937?style=flat-square)](LICENSE)

[Quick start](#quick-start) · [Skills](#skills) · [How it works](#how-it-works) · [Principles](#principles) · [Experimental](#experimental) · [Changing a rule](#changing-a-rule)

</div>

---

Coding agents write code well. Like any author, they are poor judges of their own work. `harness` settles open decisions first, lets someone else check the result, and learns from what still got through.

## Quick start

```sh
claude plugin marketplace add hotsuliakk/harness
claude plugin install harness@hotsuliakk
```

**1. Agree.** Put this in your `CLAUDE.md`:

```text
Before you change any code, ask me about open decisions that change what users get,
what happens to their data, or what is hard to undo, with your recommended answer.
Decide the rest yourself and tell me. If nothing is open, just build it.

When a change adds or alters an interface between modules, apply the
design-guardrails skill before you write it.
```

**2. Build.** The model works its own way.

**3. Verify** against what you agreed: a ticket, a spec, or this conversation.

```text
/harness:verify
/harness:verify https://github.com/you/app/issues/42
```

<details>
<summary><b>What a good contract looks like</b></summary>
<br>

Expected behavior in plain words, so it fits in any ticket. The verifier decides how to check it. No format is required; this one works well:

```markdown
**Why**
Desk staff need to see what a household already received.

**Done when**
- Staff can see all handouts of one household, newest first.
- An unknown household gives a clear error, not an empty list.

**Must stay true**
- Looking at the history never changes any data.

**Decided**
- Returned handouts are not shown.
```

</details>

## Skills

| Skill | What it does |
|---|---|
| [`specify`](skills/specify/SKILL.md) | A vague request becomes a one-screen contract that you approve |
| [`factory`](skills/factory/SKILL.md) | A contract is delivered by parallel workers, integrated in one place, verified, and handed over as a finished pull request |
| [`verify`](skills/verify/SKILL.md) | Checks by risk, independent review and QA, a verdict with evidence. Also for work that already exists |
| [`council`](skills/council/SKILL.md) | Three independent views on a hard decision, and the cheapest test that settles it |
| [`design-guardrails`](skills/design-guardrails/SKILL.md) | Deep modules, small interfaces, nothing the contract doesn't need |
| [`retro`](skills/retro/SKILL.md) | Finds what verification missed and proposes a better rule |

## How it works

Small changes skip the reviews. The reviewer sees the code but not the author's reasoning. QA sees the running product but not the code. Neither can repair what it finds.

<details>
<summary><b>Hooks</b></summary>
<br>

**Push gate**, off by default. When it is on, `git push` and `gh pr create` need a verification record for the current commit.

```sh
git config harness.requireVerification true
```

**Read-only reviewer.** The review agent can't use git commands that write, `git log`, `gh`, `rm`, `mv`, in-place edits or package installs.

Both stop mistakes, not a determined agent.

</details>

<details>
<summary><b>Requirements and other tools</b></summary>
<br>

- Python 3.9 or later for the hooks.
- A Playwright MCP server named `playwright` for QA in a browser.
- Remove other copies of these skills and agents from a project, or two versions compete.
- **Codex:** copy `skills/*` to `.agents/skills/` and `codex/agents/*` to `.codex/agents/`. Hooks don't run there, and `${CLAUDE_PLUGIN_ROOT}` in `verify` and `audit` must be replaced with the path of this repository.

</details>

## Principles

1. **Practices, not facts.** No frameworks, versions or project details. What a capable model already knows is not written down.
2. **Evidence over claims.** "Done" is a claim. A command, its output and a commit are evidence.
3. **Independent eyes.** Whoever checks the work doesn't see the author's reasoning.
4. **Effort follows risk.** A typo and a migration don't get the same process.
5. **Every rule earns its place.** It comes from a real failure, and goes when it stops helping.
6. **Enforce what must not be forgotten.** If a script can check it, the prompt doesn't have to.
7. **A human decides.** Agents propose, verify and report. People accept risk, merge and change the rules.

> [!NOTE]
> **Capable models only.** The skills are short because they rely on the model's judgment.

## Experimental

A new skill starts in [`experimental/`](experimental/skills), a separate plugin, and is tried on real work. You decide, on the evidence of the trial and `retro`, whether it moves to `skills/`, changes or goes. The experimental plugin depends on `harness` and installs it too: `pr-review` uses its `design-guardrails`, `audit` shares its store with `retro`, `backlog` hands tasks to `specify`.

```sh
claude plugin install harness-experimental@hotsuliakk
```

| Skill | What it tries |
|---|---|
| [`pr-review`](experimental/skills/pr-review/SKILL.md) | An adversarial review that trusts no claim of the author and says whether a pull request can be merged |
| [`backlog`](experimental/skills/backlog/SKILL.md) | Scattered notes, messages, issues and pull requests become a short draft of tasks and epics that you approve |
| [`audit`](experimental/skills/audit/SKILL.md) | Reads a period of your sessions, reviews and CI in one project, and proposes the cheapest checks that would have caught what you had to catch. Compressed Codex sessions need `zstd` |
| [`demo`](experimental/skills/demo/SKILL.md) | A short captioned video of a finished feature, for the people who accept it. Needs Node, Playwright and `ffmpeg` |

## Changing a rule

A rule must hold for an unrelated project in another language, and rest on two independent cases or one serious one. No skill grows past 900 words: to add a rule, shorten or remove another.

```sh
git config core.hooksPath .githooks          # scan files, messages, emails and branch names for private text
python3 scripts/scan_private.py pr.md        # git has no hook for pull request text: write it to a file and scan it
$EDITOR ~/.config/harness/private-terms.txt  # your own terms, never in this repository
python3 tests/test_scripts.py
```

---
name: factory
description: Deliver an approved contract through waves of delegated tasks, central integration and independent verification. Use only when the user asks for factory on a contract.
---

# Factory

Lead in the main session: plan, delegate, integrate, deliver. A run covers the whole cycle: it ends with a finished pull request that a person can review at once, not with intermediate results. Start from an approved contract; without one, stop and name specify. Never change the contract: when evidence contradicts it, ask. Integrate on a local branch made for this run. Starting a run allows the push, the pull request and its CI, unless the user or the project says otherwise. Never merge into the user's branch or the target, never deploy.

1. **Plan.** Split the work into tasks T1, T2 and so on. Each delivers something checkable and names the contract lines it serves, the paths it owns and the tasks it depends on. Group tasks into waves.
   - Work that sets an interface others build on is a wave of one. Do it first, apply design-guardrails, and commit it before anyone depends on it.
   - No two tasks in a wave own the same file.
   - Delegation is not a goal. If the work does not split, build it yourself and say so.
   - Plan only the next wave in detail. Keep the plan and its state in `<git common dir>/factory/`, so a new session can resume. On resume, trust git over the saved state, and reconcile the two before you dispatch or repeat work. Tell the user the plan and continue.
2. **Dispatch.** One fresh subagent per task, each in its own worktree branched from the integrated commit, in parallel. Choose the number of workers yourself. Workers run on the model and effort the user names; otherwise on your own. A brief stands alone: intent, its contract lines, all of Must stay true and Limits, owned paths, interfaces to rely on, how to check the result, what not to touch. A worker builds, tests and commits on its own branch. It never pushes, and reports a need outside its paths instead of meeting it. It returns: what changed, commands run with their results, decisions it made, what it did not verify, needs outside its paths.
3. **Integrate.** Only you write to the integration branch. A worker's report is a claim: read its diff and compare it with the paths the task owns. Settle every change outside them before you merge. Merge in dependency order and run the project's checks after each merge. Repair a conflict or a failed check yourself, or send it back as a new task. Leave commits a person can review: one understandable change each.
4. **Follow up.** After each wave:
   - a broken contract line, a regression or a missed dependency becomes a new task, without asking;
   - an optional improvement goes on a list for the user, unbuilt;
   - a change to product behavior, or to a design the user approved, is a question for the user.

   Corrective tasks form repair waves. Go on while each wave leaves fewer open failures. Stop and report when one does not, or when the same failure returns a second time; renaming work does not reset this.

   A question does not stop the run. Continue the tasks its answer cannot affect, and ask the open questions together.
5. **Verify.** When every contract line is built, run the verify skill on the integrated commit against the contract, and give it the original request too. Its verdict is the result; yours is not.
6. **Deliver.** Without stopping to ask:
   - open the pull request as a draft and take it through the Ready step of verify;
   - only if the user asked for a video, record it on the final commit, with the demo skill if it is installed. Keep it outside the repository, where it outlives the session;
   - write the description for someone who was not here: why, what changes for the user, evidence for each contract line, how to try it, open findings and decisions to confirm;
   - mark it ready for review, and only then tell the user it is done.

   If the verdict is FAIL or BLOCKED, or something else stops this, finish the rest, leave the draft and say first what is missing. Where there is no remote, deliver the same locally.
7. **Report.** The link first, then the full path of the video, if there is one. Each contract line with its state and evidence. Then the tasks and waves, what ran in parallel, follow-ups and their cause, decisions made, the unbuilt list and open questions. Log wall time, worker count, tokens, repair waves, integration conflicts and the number of times the user was asked. Write null for unknown.

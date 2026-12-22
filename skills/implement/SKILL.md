---
name: implement
description: Take a change from intent to a verified result, with decisions settled before the code. Use when asked to implement, build or add a feature, or to fix a bug that needs more than an obvious edit.
---

# Implement

For an obvious, local, reversible change: make it, run the relevant checks, report. Skip the rest.

1. **Contract.** Read the code first. Then show what "done" means as observable checks, what must not change, and the risk level by the verify skill. Consider existing data, repeated and concurrent calls, and failure half way.
2. **Gate.** Stop before the first edit when the level is L3 or an ambiguity changes the result. Ask each open question with a recommended answer, and name the verification level with its likely cost, so that the user can choose a lower one. Otherwise continue.
3. **Build** your own way, within the contract. Apply design-guardrails when an interface changes. If the contract proves wrong, return to the gate.
4. **Verify.** Hand the contract to the verify skill at the agreed level.

Never publish, merge or deploy.

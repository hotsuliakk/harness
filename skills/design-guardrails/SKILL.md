---
name: design-guardrails
description: Deep-module design checks from A Philosophy of Software Design. Use when designing or reviewing a change to a module interface or boundary.
---

# Design guardrails

Judge the change by *A Philosophy of Software Design* (Ousterhout). The enemy is complexity: change amplification, cognitive load, unknown unknowns. Scale effort to the code's expected lifetime and cost of failure, and stay inside the requested scope.

## Designing

Aim for deep modules: a small interface over a large implementation.

- Design it twice: sketch a second interface for each new or changed boundary and keep the one with the simpler common call.
- Pull complexity downward: the module absorbs configuration, ordering and special cases so its callers stay simple.
- Define errors out of existence where the semantics allow; make the remaining ones explicit in the interface.
- Make the interface somewhat general-purpose and the implementation fit today's need.

## Reviewing

Read-only. First list each mechanism the contract does not require, its cost, and the simpler rule that would make it unnecessary. This applies to repairs too. Rank a removable one as should-fix, also when it breaks no stated rule; a brief cannot lower this rank.

Then check each changed interface for red flags: shallow module, information leakage, temporal decomposition, overexposure, pass-through method, pass-through variable, repetition, special-general mixture, conjoined methods, hard to describe, non-obvious code.

Report a flag only with its location and the concrete future change it would amplify. Done when every unrequired mechanism is listed and every changed interface has a verdict: deep, or the named flag.

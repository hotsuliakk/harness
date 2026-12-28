---
name: specify
description: Experimental. Turn a vague request into a short contract that the user approves, before any code. Use when asked to specify, refine or scope a piece of work, or before handing work to factory.
---

# Specify

Draft a contract. The user decides what goes in it. Change no product code.

1. **Read first.** Read the request, the code it touches and the project's written principles. Never ask what the repository can answer.
2. **Find the open decisions.** List what the request leaves open. Keep the ones that change what users get, what happens to their data, what is hard to undo, or how much gets built. Check what the request does not mention: who may see or do this, what happens to data on failure or concurrent use, expected load and speed, what existing systems it must fit. Raise only what matters here. Decide the rest yourself.
3. **Convene a council** yourself, without asking, when a decision is hard to undo, has at least two workable answers, and the repository does not settle it. Put all such decisions into one council per contract, in standard mode. Its recommendation becomes your recommended answer in the next step, with the strongest objection. The user still decides.
4. **Ask.** One round where possible. Give each question your recommended answer and what the other answer would cost. Follow a quality word (fast, simple, secure) until it has a number or an observable test, and the conditions it is measured under. Ask what is left out.
5. **Write the contract** in plain words, on one screen:
   - **Why**: who needs this and what for.
   - **Done when**: behavior a person can observe. Add a concrete example (given, when, then) only where behavior is subtle: limits, errors, ordering.
   - **Must stay true**: what no part of the work may break.
   - **Limits**: technical conditions the result must meet even if no user would notice them: access, data integrity, speed, compatibility, architecture. Each has a reason and a number or a check. Link project rules instead of repeating them. Leave the section out if it is empty.
   - **Decided**: the user's answers. Then, marked as yours, every decision you made yourself.
   - **Not included**.

   Say what, not how: no design, files or libraries, unless the user decided them. A limit states the condition, not the mechanism: "two simultaneous requests never create a duplicate", not "a unique index". Someone who sees only the running product must be able to check every line of Done when.
6. **Check it.** Read it as a builder who never saw this conversation. Whatever that builder would have to guess, settle or ask. Look for a way to meet every written line and still miss what the user meant; close it.
7. **Approve.** Show the contract and wait. After approval, store it where the user says; propose the project's tracker. Store the original request with it, word for word: those who verify the work need both. Return its location. Any later change to it goes through the user.

If the contract does not fit on one screen, propose a split into contracts that each deliver something usable, and specify the first.

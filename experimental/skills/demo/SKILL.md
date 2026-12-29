---
name: demo
description: Experimental. Record a short captioned video of a finished feature in a browser, for the people who review or accept it. Use only when the user asks for a video or a recorded demo. It shows a result and proves nothing; checking is verify.
---

# Demo

Show a person what was built. The video never replaces verification, and its verdict never changes because the video looks good. Change no product code.

1. **When.** Record once, on the final commit, after verification and its repairs. If the work was not verified, say so in the report. When the product changes afterwards, call the video outdated and name the commit it shows.
2. **For whom.** Ask only if the request does not tell. A reviewer follows the contract line by line. A product or business person sees who needs this, what they do and what they get, without technical words. Write captions in the audience's language.
3. **Script.** Write it before you record: scenarios, their steps, one caption for each step, and what must be on the screen at its end.
   - Take scenarios from the contract. The main one comes first, then the refusals and edge cases that matter to this audience.
   - The number of scenarios sets the length. Five minutes is a ceiling, not a goal; a small feature may need forty seconds.
   - Beyond a minute or two, divide the video into chapters.
   - If it does not fit into five minutes, record one video per scenario, each understandable alone. A failed take then costs one part.
4. **Prepare.** A disposable local stack on the final commit, synthetic data, no real accounts or keys. Sign in before the recording starts. Run the whole script once without recording, then reset the data. If an answer comes from a model, check that it is right before you record.
5. **Record.** Use `film` from `${CLAUDE_PLUGIN_ROOT}/skills/demo/scripts/film.mjs`; the comment at its top is the manual. It draws captions, a pointer and chapter cards, speeds up long waits with a visible mark, and saves a frame of every step. It needs Node, `ffmpeg` and the project's Playwright. If the project has none, install Playwright in a scratch directory, never in the project. Open with a card that names the feature and the commit.
   - Show the real product. Never fake a state, an answer or a speed. Cut nothing silently.
   - A product that does not run in a browser needs its own recorder; the other steps still hold.
6. **Watch.** Open the frame of every step and compare it with the script: the right state, a caption that is true and readable and hides nothing that matters, no secrets, no errors. Record again only the video that is wrong. A defect of the product goes to the user, never around the camera. After two failed takes for the same reason, stop and report.
7. **Report.** The path of each video, its length, the commit, the time of each chapter, and what the video does not show. Keep videos out of git unless the project stores them there. Publish or attach them only when the user asks.

For the trial, log the minutes spent, the number of takes and what the user asked to change in the video.

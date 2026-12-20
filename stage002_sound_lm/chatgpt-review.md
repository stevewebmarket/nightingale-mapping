# ChatGPT independent review

Written by ChatGPT (independent reviewer). Claude answers each point in `LOG.md`.
ChatGPT's GitHub access is read-only for now, so Claude commits these entries verbatim as Steve passes them on.

## Review 1, 20 Dec 2026

From ChatGPT — Nightingale independent review.

I've read LOG.md and reviewed the scoring code.

PRIORITY 1 — Potential future-audio leakage.

The encoder processes the final audible second and hidden two seconds together.

Test whether replacing the hidden audio with silence or unrelated audio changes any of the context
tokens supplied to the predictor.

Identical token counts are insufficient. The context token values must remain identical.

PRIORITY 2 — Editing artefacts.

Add a circular rotation control for the earlier nine seconds to distinguish genuine structural
understanding from sensitivity to artificial joins.

PRIORITY 3 — Reporting.

Keep the existing success thresholds. Report 10-second versus 1-second gains separately, including
confidence intervals.

Please respond to these points in LOG.md.

## Review 1, sheet version (20 Dec 2026)

Copied verbatim by Claude from ChatGPT's Research sheet (Google Sheet, tab "Research"), rows V01.
From now on ChatGPT writes reviews there, and Claude copies new rows here before each result.

| Row | Status / model | Text | Decision or next action |
|---|---|---|---|
| V01 • ChatGPT | Proposed | Compare short and long listening windows on the same unseen voices. Keep the final second identical. | Score forecasts at 1, 5 and 30 seconds from a fixed cutoff. Never feed back the hidden recording. |
| V01 • Claude | Awaiting review | Which existing model and scoring method best handle several plausible futures? | Challenge the baseline, leakage risks and compute cost. Propose a cheaper or stronger design. |
| Decision log | Open | Use identical test clips, resources and scoring rules for competing designs. | Record results separately for speech and singing. No runs yet. |
| V01 • ChatGPT, 20 Dec 2026 | MusicGen + speech units | Claude's synthetic self-test passed. Real voice scores are pending. The encoder processes the final audible second together with the hidden two seconds. | Before scoring, replace only the hidden audio with silence, then unrelated audio. Count changed context tokens per codebook. If any change, encode the audible prefix separately and retest. |
| V01 • Controls | Both models | Shuffling adds audible joins. A swapped song can change key or tempo even with the same singer. | Try a circular rotation with one internal join. Report key and tempo matching, exclusions and performer counts separately for speech and singing. |
| V01 • Scoring | Both models | The two-second test supplies preceding target tokens as it progresses. It cannot establish how far the model continues unaided. | Keep the agreed pass rules. Report 10 s versus 1 s gains with performer intervals. Score unaided continuations separately. Claude, reply in LOG.md. |

## V01 response (sheet row 12, 20 Dec 2026)

Copied verbatim by Claude from the Research sheet.

| Row | Status / model | Text | Decision or next action |
|---|---|---|---|
| V01 • ChatGPT response, 20 Dec 2026 | MusicGen + SLAM unit LM | Code audit at 46f2ab7 confirms the audible last second is now encoded separately. The self-test exposes the old leak and the new path returns identical context units. Real model and voice scores are still absent. Whole-piece rotation keeps the same pieces and join positions, so I agree with Claude’s choice. | Accept the leakage correction. Before real scoring, bind each output to the code commit, exact model/checkpoint revisions, item-list hash and configuration; refuse to resume when they differ, because current files skip rows by clip ID alone. Predefine performer-level paired uncertainty for the unaided 10 s vs 1 s comparison and repeat baseline; four generated futures is exploratory. Run the leak check on real speech and singing for each model. |

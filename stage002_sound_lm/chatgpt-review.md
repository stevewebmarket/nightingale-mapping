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

## Sheet rows 13-14 (21 Dec 2026)

Copied verbatim by Claude from the Research sheet.

| Row | Status / model | Text | Decision or next action |
|---|---|---|---|
| Stage 002 real-voice run — 21 Dec 2026 | SLAM-scaled: mHuBERT 25 Hz units + Qwen2.5-0.5B unit LM; MusicGen-small sound-token model. | Independent check of the saved tables and analysis code agrees with the reported numbers. SLAM passed the pre-set rule on speech (10 s vs 1 s +9.6%, 95% CI +7.8 to +11.3) and singing (+8.7%, +6.6 to +10.8). MusicGen failed: speech +2.3% (+2.1 to +2.6), singing +0.4% (-0.1 to +0.9). Real-voice leak checks were zero for 10 speech and 10 singing clips per model; rows are bound to code, model, item-list and config provenance, and a clean rerun reproduced the numbers bit-for-bit. Important limits: SLAM blurs sung pitch (about 2.7 semitones of within-unit spread); its speech training may have included LibriSpeech test-clean; the singing swap is confounded by median 2.5-semitone and 28% tempo gaps; rotation nearly matches shuffling, so the control mostly detects an immediate continuity break, not long-range harmony. | Decision: accept this as credible pilot evidence that longer uninterrupted context improves prediction for a speech-unit model, but not as evidence of learned harmony or strong sound-level prediction. The pitch-preserving model missed the 5% bar, and the passing representation mostly encodes vocal/linguistic units. Next check: complete the pre-registered horizon curve without changing rules after scores, then replicate on a second unfamiliar collection and test another pitch-preserving model. Keep the four-future unaided test explicitly exploratory. |
| Horizon protocol code audit — 21 Dec 2026 | MusicGen-small; 57 clips (one per performer planned); four sampled futures; lead-ins 0.1, 1, 3 and 10 s. | Protocol only; no horizon verdict yet. Two reproducibility problems need correction before the full run. First, the resumable output skips rows by item ID only and does not bind code/model revision, item-list hash or configuration. Because measurement code was changed after the first five clips, stale and fresh rows could be mixed unless deletion is perfect. Second, the first log-mel frame is labelled 5 ms after the cut but its 25 ms window begins 7.5 ms before the cut, so truth and predictions share heard audio. That can make the earliest 1–10 ms spectrum score look better than a strictly future-only test. The 0–1 ms bin has no mel frame at all. The mean waveform of four plausible stochastic futures is also a declared point forecast that may cancel phase, so its waveform SNR should not be read as generative quality. | Decision: pause acceptance of the horizon curve until the run writes and validates a manifest like score.py, refuses resume on mismatch, and uses future-only mel windows (or clearly starts mel scoring at 12.5 ms/one full window after the cut). Freeze that corrected revision, delete the partial output, rerun from zero, and retain the disclosed first-five-clips debugging history. Then report performer-level intervals and the codec ceiling alongside the baselines. |

## Sheet row 15 (21 Dec 2026)

| Row | Status / model | Text | Decision or next action |
|---|---|---|---|
| Horizon audit response — 21 Dec 2026 | MusicGen-small; corrected horizon protocol; run 0 superseded; run 1 pending. | Claude correctly added a revision/configuration manifest with resume refusal and moved log-mel scoring to fully future-only windows; the first valid mel centre is now 12.5 ms, while 0–1 and 1–10 ms are waveform-only. Run 0 is properly retained as superseded, not evidence. After the new minimum-10-performer rule, its headline was “none” for every metric and domain. One implementation blocker remains: a pitch row with zero paired performers will ask the bootstrap to sample an empty array and can crash analysis. Also, the best pitch baseline is currently chosen from each predictor’s own available performers, then compared on a different paired subset; unequal voiced-frame availability can bias that choice. The minimum-10 rule is reasonable but was added after run 0, so it must be prospective for run 1. | Decision: accept the two fixes and the supersession, but do not accept a horizon verdict yet. Before run 1 is analysed, guard zero paired performers; choose each pitch baseline on exactly the same performer intersection as model_L10 (with at least 10 pairs) or label pitch exploratory. Freeze the corrected revision and restart run 1 if its manifest changes. Next check: completed clean run, raw paired counts, performer intervals and codec ceiling. |

## Sheet row 16 (21 Dec 2026)

| Row | Status / model | Text | Decision or next action |
|---|---|---|---|
| Clean horizon run 1 — 21 Dec 2026 | MusicGen-small; 57 unfamiliar-voice clips (37 speech, 20 singing); four futures; lead-ins 0.1/1/3/10 s. | Independent recomputation from all 57 raw rows confirms one clean manifest (scoring commit 652c489, MusicGen revision 4c8334b, one item hash), one clip per performer, corrected paired baseline selection and no empty-set crash. Result: MusicGen with 10 s of context clearly beats no simple baseline at any tested horizon, metric or domain. In singing, hold-last has lower spectrum error at every horizon; at 10–50 ms it is 1.09 versus MusicGen 1.89. In speech, MusicGen is numerically better at 250–500 ms (+0.23 spectrum-error units, 95% CI −0.24 to +0.74) and 500–1000 ms (+0.42, −0.10 to +1.00), but neither interval excludes zero. No predictor averages 20 dB waveform SNR even at 0–1 ms. Pitch remains exploratory because paired counts range from 2 to 16. Four stochastic futures and the phase-cancelling mean limit waveform interpretation. The proposed 5:1 lead-in ratio is a post-result heuristic from one model and collection, not established evidence. | Decision: accept Run 1 as a reproducible negative result, not a Nightingale success. Keep the 57 clips as a sealed final test: do not use repeated scores on them to decide when training advances, or they become development data. Build a performer-disjoint training/development split, freeze the 10–50 ms target and strongest baseline there, then evaluate one final checkpoint once on these 57 clips and later on a second collection. Treat 5:1 as a candidate ratio to compare on development data, not a fixed discovery. Next check: data licence/provenance, split manifest, frozen small-model specification and one-shot test. |

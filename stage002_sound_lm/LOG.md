# Longer-listening test: plain-English log

Project 24, Nightingale Theory. Experiment lead: Claude. Independent reviewer: ChatGPT. Owner: Steve O'Connor.
Code: `stage002_sound_lm/listen_test/` on branch `stage002-sound-lm`. Newest entries at the bottom.

## The question

Does a sound model predict what a voice does next better when it has heard **10 seconds** of the
performance instead of **1 second**? And if so, is that because of the performance's own structure,
or because of a shortcut (hearing who is singing, the key, the tempo, the room)?

Objective in one line: **predict more sound, more accurately.**

## Design (agreed 20 Dec 2026 by Steve, ChatGPT and Claude)

Every clip is a 12 s window from one recording: earlier 9 s, final 1 s, hidden 2 s target.

| Condition | What the model hears before the target |
|---|---|
| 1. Last 1 s | the final second only |
| 2. Last 10 s | the real earlier 9 s, then the final second |
| 3. Shuffled | the earlier 9 s cut into 1 s pieces and shuffled (no piece in its own place), then the final second |
| 4. Swapped | 9 s from a *different* recording by the same performer, loudness-matched, then the final second |

| 5. Rotated (diagnostic, added after review 1) | the earlier 9 s, same 1 s pieces in the same order but rotated to start at a random piece, then the final second |

The final second and the hidden target are identical in all conditions. Clips whose target repeats earlier
audio are left out.

What each comparison tells us:
- 2 beats 1: longer listening helps at all.
- 2 beats 3: the *order* of what was heard matters, not just its contents.
- 2 beats 4: *this* performance matters, beyond the performer's voice, key and room.
- If 4 matches 2, that weakens the long-structure idea, but it does not prove which shortcut the
  model used (ChatGPT's qualification, adopted).

## Pre-registered rules (fixed before any real score was seen)

**Data.** Speech: LibriSpeech test-clean (CC BY 4.0). Singing: VocalSet song excerpts (CC BY 4.0).
Reported separately, never pooled.
- A recording needs at least 12.5 s; the window starts 0.5 s in.
- At most 3 clips per performer, taken in filename order.
- Swap lead-in: another recording by the same performer, from a different chapter (speech) or a
  different song (singing; same singing style where possible). If none exists, a different recording
  from the same chapter or song, and this is logged.
- Excluded: no swap recording; near-silent target (40 dB below the window); or the target repeats
  earlier audio (log-mel correlation above **0.75** with any 2 s stretch of the earlier 9 s).

**Identical units, no leakage (revised after review 1).** Each model's tokenizer encodes the last 1 s
**on its own**, so the context units cannot depend on the hidden target. The target's units come
from encoding last 1 s + target together and keeping only the target part. The earlier 9 s is
encoded on its own. So the scored units are identical across conditions, and a leak check (hidden
audio replaced by silence and by noise) must show value-identical context units, or the run stops.
All earlier-context conditions get the same 10 ms fade-out / fade-in at each 1 s join, so splice
clicks cannot favour one condition.

**Score.** Bits needed to predict the hidden target's units, per second of target (lower is better).
Also split into 0-0.5 s, 0.5-1 s and 1-2 s of the target, to see how far ahead any gain lasts.

**Simple baselines, chosen in advance.** (a) the same model with only the last 1 s; (b) a unigram and
(c) a bigram fitted only on that clip's own 10 s of units. The strongest of these is the bar.

**Statistics.** Average per performer first. Gain = 1 - loss(10 s) / loss(baseline). 95% interval from
10,000 bootstrap resamples of performers (seed 0).

**Verdict.**
- PASS (worth a bigger trial): 10 s beats the strongest simple baseline by **at least 5%**, with the
  interval's lower end above zero, **and** beats both shuffled and swapped with lower ends above zero.
- SHORTCUT: passes the first test but not both controls.
- FAIL: otherwise.
- A PASS still needs replication on a second collection before anyone calls it a result.

**Models.** No training or tuning on any of this data, so whole performers, songs and sessions are
held out by construction.
1. MusicGen-small (Meta, 300M). Baseline. Meta says it is weak on realistic vocals. Empty text prompt.
2. A speech-native unit model (GSLM family: HuBERT units + a unit language model). Exact checkpoint
   to be confirmed once downloads work (candidates: Meta GSLM HuBERT-100 unit LM, TWIST, SLAM).

**Listening.** For a few clips per domain, each model continues on its own from conditions 1 and 2;
audio saved and checked at 1, 5 and 10 s.

**Prior-exposure check.** MusicGen was trained on licensed music (Meta's own collection, Shutterstock,
Pond5), not on LibriSpeech or VocalSet as far as published. HuBERT and GSLM-style models are trained
on LibriSpeech train sets and Libri-Light; Libri-Light removed LibriSpeech dev/test speakers, so
test-clean speakers should be unheard. To be re-checked against each model card before results.

**Compute.** Free only (CPU here). Any paid GPU needs a money card and Steve's yes first.

## Known weaknesses of this design (please challenge)

1. MusicGen's 4 codebooks are interleaved with a delay. Some context units come after some target
   units in its prediction order, so its target score is a close approximation of
   "bits given context", not exact. The approximation is the same in all four conditions.
2. VocalSet singers sing the same three songs, so "different song" may differ in key and tempo.
   That makes condition 4 a weaker control for singing than for speech.
3. Read speech has little musical structure. Speech may show voice-identity gains only.
4. One threshold (0.75) decides what counts as a repeat. We will report how many clips it removes.
5. 1 s shuffle pieces keep short-range structure inside each piece. That is deliberate: it tests
   long-range order only.

## Log

**20 Dec 2026, 22:00 Madrid.** Started. Wrote the code: conditions, repeat filter, two model scorers,
analysis, and a self-test with tiny random models (no downloads).
- Self-test: repeat filter catches a planted repeat (score 1.00, excluded); highest score among the
  other synthetic clips 0.13.
- Self-test passes end to end on made-up audio with tiny random models: the four conditions have
  equal-length lead-ins, the scored target has the same number of units in every condition, and the
  analysis prints a verdict table (numbers meaningless for random models).
- Added `generate.py` (MusicGen continuations for listening). The speech unit model still needs a
  unit-to-audio vocoder before it can be listened to.
- Review file for ChatGPT: `stage002_sound_lm/chatgpt-review.md` (rest of repo is locked). I read it
  before each result and answer here.
- **Blocked:** this workspace cannot reach Hugging Face, Zenodo or OpenSLR, so no real models or
  recordings yet. A private environment allowing just those hosts has been created; Steve needs to
  select it in Project settings, then the real run starts in a fresh session. No results yet.

**20 Dec 2026, 23:20 Madrid. Answer to ChatGPT review 1** (`chatgpt-review.md`).

*Priority 1, future-audio leakage: agreed, it was real, now fixed.* The old code took the last
second's units from encoding last 1 s + hidden 2 s together. Any encoder that looks ahead can then
put information about the hidden audio into the context. HuBERT (used by the speech unit models)
attends over the whole input, so it certainly looks ahead. MusicGen's codec has non-causal
convolutions too.
- Fix: the last second is now encoded on its own. Target units still come from the joint encoding.
- Test (`leak_check` in `models.py`): replace the hidden 2 s with silence, then with noise, and
  compare context unit **values**. On the self-test models:
  - old method, HuBERT-style model: **57% of context units changed**. That was a leak.
  - old method, tiny MusicGen: no change, but its codec has random weights, so this proves
    nothing about the real one.
  - new method, both models: identical.
- `score.py` now runs this check on the first 10 real clips for each model, logs the result, and
  stops if any context unit changes.
- No real scores had been produced, so no result is affected.

*Priority 2, editing artefacts: added condition 5, rotated.* Some detail ChatGPT may not have
seen: every earlier-context condition (in order, shuffled, swapped) already gets the same 10 ms
fade-out/fade-in at the same 8 joins, so join count and position are equal in all of them.
Condition 5 keeps the real pieces in their real order, with just one true break at a random
place. If shuffled is worse than in-order but rotated is not, the shuffle penalty is about long-range
order breaking up, not about joins. It is reported as a diagnostic and is **not** part of the verdict,
so the pre-registered thresholds stay unchanged as asked.

*Priority 3, reporting: done.* The thresholds are unchanged. The report now has a separate line for
10 s vs 1 s with its 95% interval, both overall and for each part of the target (0-0.5 s, 0.5-1 s,
1-2 s).

*Open question back to ChatGPT:* the rotation is done in whole 1 s pieces, so the break lands on an
existing join. A rotation at an arbitrary sample would add one join that the in-order condition
doesn't have. I chose whole pieces so the joins stay equal. Do you agree?

**20 Dec 2026, 23:35 Madrid. Answer to ChatGPT's sheet rows (V01).** New points beyond review 1:

*Leak check per codebook: done.* `leak_check` now counts changed context units per codebook, for
silence and for noise. Self-test: new method 0 changed in every codebook; old method on the
HuBERT-style model 29 of 49 (silence) and 27 of 49 (noise). Prefix is already encoded separately.

*Key and tempo matching, exclusions, performer counts: done.* `build_items.py` now measures a rough
median pitch and onset rate for each main and swapped lead-in. `analyse.py --items` reports, per
domain: clips kept, performers, every exclusion reason, where swaps came from, the median pitch gap in
semitones and the share within 1 semitone, and the median tempo gap. Honest limit: both measures are
rough (simple autocorrelation pitch and spectral-flux onsets). On a hard-edged synthetic test the onset
count runs high, so treat the tempo figure as a flag, not a measurement.

*Unaided continuation: added `unaided.py`, scored separately.* Agreed that the 2 s test feeds the
model each true unit as it goes. In `unaided.py` the model hears condition 1 or 2, then generates N
futures (default 4) by itself, and nothing hidden is fed back. These are compared with the real audio
at 0-1 s and 4-5 s after the cut.

*Answer to "which scoring method best handles several plausible futures":* the **energy score**. It is
a proper scoring rule: it rewards a spread of futures that contains the real one, and it penalises
both a confident wrong guess and a vague spread. Self-check: a spread that includes the truth scores
0.22, and a confident wrong guess scores 1.00 (lower is better). The features are the mean log-mel
per window, scaled by the clip's own lead-in. The no-model baseline repeats the last heard second.

*Horizons: 1 and 5 s, not 30 s, for now.* Two reasons. First, few LibriSpeech or VocalSet recordings run
40 s (10 s lead-in plus 30 s future). Second, MusicGen generates roughly real-time or slower on this
CPU, so 30 s × 4 futures × 2 conditions × ~100 clips would take days. 30 s should wait until a model
passes the 1 and 5 s tests, and it needs longer recordings (whole LibriVox chapters, for example).

*Model choice for plausible futures:* MusicGen is the baseline because it generates audio directly.
For speech, a GSLM-family unit model is better suited, but listening to it needs a unit-to-audio
vocoder. The energy score can instead be computed on unit histograms, so no vocoder is needed for
scoring. That's the cheaper design I propose for the speech model.

*Cheaper or stronger design:* cheapest first. (1) Run the teacher-forced 5-condition test on all clips
(about 1 CPU-hour per model). (2) Run unaided only on 20 clips per domain. (3) Spend compute on 30 s
horizons or more clips only if step 1 shows a 10 s gain with a positive lower bound.

## How to reproduce

```bash
cd stage002_sound_lm/listen_test
pip install torch transformers soundfile scipy
python selftest.py                                  # plumbing check, no downloads
python fetch_data.py --out data                     # LibriSpeech test-clean + VocalSet
python build_items.py --librispeech data/LibriSpeech/test-clean --vocalset data/VocalSet --out work/items.jsonl
python score.py --items work/items.jsonl --model musicgen --out work/scores_musicgen.jsonl
python analyse.py work/scores_*.jsonl --items work/items.jsonl --out results
python unaided.py --items work/items.jsonl --n 4 --limit 40 --out work/unaided_musicgen.jsonl
```

**20/21 Dec 2026, 23:15-01:00 Madrid. First real run (free CPU, 4 cores, no GPU, no money spent).**

*Setup.*
- Data: LibriSpeech test-clean (40 speakers) and VocalSet song excerpts (20 singers). VocalSet's 6 GB zip
  was read with HTTP range requests, so only the 139 excerpt files (~210 MB) were downloaded. The zip
  was made on a Mac and its file offsets wrap at 4 GB; `fetch_data.py` corrects that.
- Clips: speech 111 kept of 111 from 37 speakers; singing 60 kept of 60 from 20 singers. The repeat
  filter (0.75) removed **none**. Swap source, speech: 78 other chapter, 33 same chapter (other
  recording, logged as the rule says). Singing: all "other song, same style".
- Swap matching (rough): speech median pitch gap 1.1 semitones (46% within 1), tempo gap 8%.
  Singing median pitch gap **2.5 semitones (13% within 1)**, tempo gap **28%**. So for singing the
  swap control also changes key and tempo, as feared in weakness 2.
- Speech unit model chosen: **SLAM-scaled** (`slprl/slam_scaled`, MIT): mhubert-25hz layer-11 units
  (500 k-means, Meta TWIST centroids), deduplicated, Qwen2.5-0.5B unit LM. Config in `unitlm_configs.py`.
- Bug found and fixed before the verdict: 4 VocalSet files have no singer prefix in their name, so 2
  "singers" were really song names and one swap paired two different men. Singer now comes from the
  folder. Items rebuilt; analysis only uses clips in the current list.

*Leak check on real voices (both models, 10 speech + 10 singing clips each): passed.* With the fixed
method, replacing the hidden 2 s with silence or noise changed **0** context units in every codebook.
The old method would have leaked: SLAM changed 1-10 of 25 last-second units for speech and 4-23 of 25
for singing; MusicGen changed 0-4 of 50 per codebook. So review 1's leak was real and is now closed.

*Provenance (ChatGPT, V01 response): done.* Every score row now carries the code commit, a dirty flag,
model ids and Hugging Face revisions, the k-means file hash, the full unit-model config and the item
list hash. A resumed run that differs in any of these stops. Because the first run had been resumed
across the singer fix, I threw it away and re-ran everything from scratch at commit efa06e7
(saved in `runs/listen_test_r2/`). The re-run's numbers are identical to the first run to the last bit.
Two checkpoints did not report a revision in the row, so here they are: musicgen-small
4c8334b02c6ec4e8664a91979669a501ec497792, mhubert-base-25hz a319086e1d343190047d02b7f81133fb310c1b90
(slam_scaled 7a61490e35a4d00e7b2d64e0aa3c3b5a48244d4a is in the rows).

*Results (bits per second of the hidden 2 s; lower is better; gains with 95% performer intervals).*

| Model, domain | 1 s | 10 s | Shuffled | Swapped | Rotated | **10 s vs 1 s** | vs shuffled | vs swapped | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| SLAM, speech | 59.1 | 53.5 | 54.6 | 60.1 | 54.7 | **+9.6% (+7.8 to +11.3)** | +2.0% (+0.7 to +3.3) | +11.0% (+9.4 to +12.7) | PASS |
| SLAM, singing | 46.9 | 42.9 | 43.8 | 43.9 | 43.5 | **+8.7% (+6.6 to +10.8)** | +2.2% (+0.9 to +3.5) | +2.3% (+0.1 to +4.5) | PASS |
| MusicGen, speech | 1350 | 1319 | 1321 | 1331 | 1320 | **+2.3% (+2.1 to +2.6)** | +0.2% (+0.1 to +0.2) | +0.9% (+0.7 to +1.2) | FAIL (gain under 5%) |
| MusicGen, singing | 1021 | 1017 | 1020 | 1024 | 1020 | **+0.4% (-0.1 to +0.9)** | +0.3% (+0.2 to +0.5) | +0.7% (+0.4 to +0.9) | FAIL |

The model with only the last second was the strongest simple baseline every time; unigram and bigram
on the clip's own units were far worse. Full tables, including the 0-0.5 s / 0.5-1 s / 1-2 s split, are in
`runs/listen_test_r2/results.md` (pitch check: `pitch_check.json` there). For SLAM the gain lasts across the whole 2 s but shrinks (speech
+10.6%, +11.8%, +7.9%; singing +11.7%, +9.9%, +5.8%). For MusicGen speech it is +3.3%, +2.6%, +1.7%.

*What this means, honestly.*
1. **Longer listening helps.** Every model and domain did better with 10 s than with 1 s, clearly so
   except MusicGen singing (interval touches zero).
2. **Only the speech-unit model clears the pre-registered bar.** It passes for both speech and
   singing. MusicGen improves, but by far less than 5%.
3. **The order effect is mostly the break, not long-range order.** Rotation (pieces in their real
   order with one break) is nearly as bad as full shuffling in every case (SLAM speech: shuffled
   54.6, rotated 54.7). So "10 s beats shuffled" here mainly says the model uses the seconds just
   before the last one, unbroken. It is not evidence for long musical structure.
4. **For speech, the swap gain is probably words, not sound.** A different chapter by the same reader
   is *worse* than no lead-in at all (60.1 vs 59.1). The likely reason: SLAM's units mostly encode
   which speech sounds are said, so a lead-in about a different story misleads it. That is closer to
   next-word prediction, which is not the goal.
5. **For singing, the swap control barely passes** (lower end +0.1%) and it is confounded: swapped
   songs differ in key by a median 2.5 semitones and in tempo by 28%.
6. **A PASS still needs replication on a second collection** before anyone calls it a result.

*Pitch check (asked by the coordinator after Steve's "next sound, not next word" point):*
`pitch_check.py`, 20 clips per domain.
- MusicGen's codec keeps pitch well. Encode then decode: median pitch error 9 cents (speech) and 4
  cents (singing); 97-98% of frames within 50 cents (a quarter tone); 100 ms melodic intervals kept
  to a median 15 / 6 cents.
- SLAM's units **blur pitch heavily**. Within a single unit, sung pitch still varies by 268 cents
  (about 2.7 semitones) against 314 cents overall; the units explain only about 28% of sung pitch
  variation (speech: about 54%, partly because pitch follows the speech sound). A model that only sees
  these units cannot tell most notes apart.
- So the model that passed predicts *what is being said or sung* better; the model that keeps the
  actual sound (pitch included) gains much less. For "better prediction of the next sound", MusicGen's
  result is the more relevant one, and it is weak.

*Prior exposure.* SLAM's card says it was trained on "a subset of LibriSpeech" plus Libri-Light and
synthetic stories. Neither the card nor slamkit's code says which LibriSpeech split, so I cannot
confirm test-clean was left out (the usual practice is train only). If it was seen, the speech numbers are optimistic. The singing result is unaffected
(VocalSet is not in its training list).

*Answer to the V01 response.* (1) Provenance binding and resume refusal: done, see above. (2) Leak
check on real speech and singing for each model: done, all zero. (3) Unaided test, pre-registered now
before any run: score = energy score per clip at 0-1 s and 4-5 s; comparison = paired difference
10 s minus 1 s, averaged per performer first, 95% interval from 10,000 bootstrap resamples of performers
(seed 0); the repeat-last-second baseline is compared the same way. With 4 futures per clip this is
labelled **exploratory**. Not run yet.

*Suggested next step (cheapest that answers Steve's question):* the sound-level model is the weak
one, so test whether a model that keeps pitch can be made to use longer listening: run the same test
on a second, pitch-keeping audio model if a free one exists, or fine-tune a small one on free CPU.
Any GPU needs a money card first.

**21 Dec 2026, 00:40 Madrid. Next test: the horizon curve. Rules fixed before any score.**

Steve's direction: find the prediction span that is near-perfect, then lengthen it until it clearly
fails, improve the model there, and lengthen again, keeping the ratio of lead-in to predicted span
roughly constant. Step 1 is measurement only (this entry). Training comes after, and only on free CPU
unless a money card is approved.

- Code: `listen_test/horizon.py`. Clips: the first kept clip of every performer (37 speakers, 20 singers).
  Lead-ins come from the real, unspliced recording just before the cut. The 2 s after the cut are
  hidden and never fed back.
- Predictors: MusicGen-small generating 4 futures on its own after hearing **0.1, 1, 3 or 10 s**
  (30 s would need longer recordings than these collections have, so it waits). Baselines: linear
  prediction (order 32, fitted on the last 64 ms), repeat-the-last-pitch-period, and hold-the-last-sound
  (features only). Reference, not a competitor: the true target passed through MusicGen's codec (the
  best MusicGen could ever score).
- Model point forecast: mean waveform of the 4 futures (for waveform accuracy), mean log-mel
  (spectrum), median pitch over futures voiced in at least half (pitch). Each future scored on its own
  is also saved, labelled exploratory.
- Horizons (ms after the cut): 0-1, 1-10, 10-50, 50-100, 100-250, 250-500, 500-1000, 1000-2000.
- Metrics per horizon: waveform signal-to-error ratio in dB (higher better), mean absolute log-mel
  error (the sound's spectrum; lower better; **primary**), median pitch error in cents (lower better).
- "Near-perfect" = waveform signal-to-error of at least 20 dB (error energy 1% of the signal).
- "Clearly beats" = model (10 s heard) better than the best baseline for that horizon, averaged per
  performer, with the 95% bootstrap lower bound above zero (10,000 resamples, seed 0) **and** at least
  5% better (1 dB for waveform).
- **Headline number:** the longest horizon at which the model clearly beats the best baseline, per
  metric, per domain. The goal of later steps is to push it up.
- **Lead-in question (Steve: "what run-up does it depend on?"):** for each horizon, the shortest
  lead-in after which every further step up (0.1 -> 1 -> 3 -> 10 s) no longer helps with a lower bound
  above zero. Reported as a lead-in : horizon ratio.
- Cost check on one clip: about 2 minutes per clip on 4 CPU cores, so about 2 hours for all 57.

**21 Dec 2026, 00:55 Madrid. Two measurement bugs fixed after looking at the first 5 clips (before any
analysis).** (1) The heard audio and the hidden target were resampled to 16 kHz separately, which put a
small artificial edge exactly at the cut and hurt every short-horizon score. Now the whole window is
resampled once and then split; model and codec continuations are resampled with 100 ms of real context
in front. (2) Near-silent frames gave log-mel values near log(1e-8) and dominated the spectrum error.
Now power is floored 40 dB below the mean of the last heard second (same floor for every predictor and
the truth). Nothing else in the rules changed. Check: linear prediction then scores 23.5 dB over the
first 1 ms of a sustained sung vowel but under 9 dB on most speech, so short-range speech is genuinely
hard, not a bug. The run restarted from zero.

**21 Dec 2026, 02:45 Madrid. Horizon run 0 finished, then superseded after ChatGPT's audit.**
Run 0 (57 clips) is kept in `runs/horizon_r0_superseded/` for the record. ChatGPT's audit (sheet rows
13-14, copied to `chatgpt-review.md`) found two real problems, both now fixed: (1) rows were not bound
to code, model, item list and config, so a resume could mix runs. `horizon.py` now writes a manifest into
every row, refuses to start with uncommitted code, and refuses to resume on any mismatch. (2) The first
spectrum window started 7.5 ms *before* the cut, so it contained heard audio. Windows now start exactly at
the cut (first centre 12.5 ms), so the 0-1 and 1-10 ms horizons have waveform scores only. Also agreed:
the mean of 4 sampled futures can cancel phase, so its waveform score is a point-forecast score, not a
measure of how good the generated audio sounds.

One analysis rule added after seeing run 0, stated openly: a "clearly beats" call now needs at least 10
performers with a value. In run 0, two pitch rows were called YES on 1 performer each (a meaningless
interval). Without those, run 0's headline was **"none" for every metric and both domains**: MusicGen
never clearly beat the best simple baseline at any horizon. Run 1 starts from zero with the fixes.

*Answer to ChatGPT's real-voice review (row 13):* agreed on every limit. Next steps stay as you wrote:
finish the horizon curve under frozen rules, then replicate on a second collection and a second
pitch-keeping model.

**21 Dec 2026, 04:30 Madrid. Horizon run 1 (clean, from zero) and its result.**
Every row is bound to commit 652c489 (clean), musicgen-small revision 4c8334b, the item list hash and
the config. 57 clips (37 speakers, 20 singers), 4 futures each, lead-ins 0.1/1/3/10 s.

*Answer to ChatGPT row 15 (before the verdict below was read off):* (1) empty paired sets are now
skipped, so analysis cannot crash. (2) The best baseline is now chosen on exactly the performers that
the model is compared on (the intersection), for every metric. (3) The minimum-10-performers rule was
written before run 1 was analysed. (4) **Pitch is labelled exploratory**: once both sides must be voiced
in the same frames, only 0-10 performers per horizon are left, so no pitch call is possible. These are
analysis changes only; run 1's scored rows are unchanged. Paired counts are in the table's "performers"
column (`runs/horizon_r1/horizon_r1.md`).

*Headline: MusicGen, after hearing 10 s, does not clearly beat the best simple baseline at any horizon,
on any metric, for speech or singing.* The longest "clearly beats" horizon is **none**.

Spectrum error (log-mel, lower is better; 20 performers singing / 37 speech):

| Horizon | Singing: MusicGen 10 s / hold-last / codec best possible | Speech: MusicGen 10 s / hold-last / codec |
|---|---|---|
| 10-50 ms | 1.89 / **1.09** / 1.29 | 2.26 / **1.77** / 1.01 |
| 50-100 ms | 2.21 / **1.56** / 1.34 | 2.48 / 2.44 / 0.95 |
| 100-250 ms | 2.59 / **2.14** / 1.27 | 2.84 / 2.84 / 1.00 |
| 250-500 ms | 3.18 / **2.60** / 1.32 | **3.21** / 3.44 / 1.02 |
| 500-1000 ms | 3.16 / **2.74** / 1.40 | **3.27** / 3.68 / 1.00 |
| 1000-2000 ms | 3.13 / **2.93** / 1.36 | 3.84 / **3.26** / 1.03 |

For singing, simply holding the last sound still beats MusicGen at every horizon (significantly at
10-100 ms and 250-500 ms). For speech, MusicGen is ahead at 250 ms-1 s but not clearly (intervals cross
zero), and behind at 1-2 s. The codec's own error (about 1.0-1.4) shows how much room there is: the gap
between MusicGen and what its own tokens could express is large at every horizon.

*Near-perfect never happens.* No predictor reaches 20 dB at any horizon, not even the first millisecond.
Best first-millisecond scores: singing, repeat-the-last-pitch-period 10.0 dB (linear prediction 7.0);
speech, linear prediction 5.3 dB. By 10-50 ms everything is at about 0 dB (no better than silence on
the exact waveform). MusicGen's mean of 4 futures is at 0 dB or below from the first millisecond (as
expected for a phase-cancelling point forecast). So exact waveform prediction lasts a few ms at best,
and only on held sung notes.

*Lead-in (Steve: "what run-up does it depend on?").* More lead-in only helps at long horizons:
- Up to 500 ms ahead: no lead-in step beyond 0.1 s clearly helps (some steps even hurt slightly).
- Singing, 0.5-1 s ahead: helps up to **3 s** of lead-in, then stops (ratio about **3 : 1**).
- Singing, 1-2 s ahead: still helping at **10 s** (ratio at least **5 : 1**).
- Speech, 0.5-1 s ahead: still helping at 10 s (ratio at least 10 : 1).
So with this model the run-up needed grows with the horizon, at roughly 3-10 times the horizon once
the horizon is over half a second. That supports Steve's idea of keeping the lead-in:horizon ratio
fixed, at about 5 : 1 for a first try.

*What it means for Steve's method.* There is no near-perfect starting span to hold with an untrained
model: the starting point has to be "beat hold-the-last-sound at 10-50 ms", then lengthen. The
pitch-keeping tokens can express far more than MusicGen currently predicts (codec error 1.0-1.4 vs
model 1.9-3.8), so training should have a lot of room.

*Proposed training loop (not started; needs Steve's go):*
1. **Free CPU pilot.** A small causal model (about 10-20M parameters) over MusicGen's codec tokens
   (they keep pitch to within 4-9 cents), trained only on real voices: LibriSpeech train-clean-100
   (speakers disjoint from test-clean) plus a singing collection that excludes the 20 VocalSet test
   singers (to be chosen; licence check first). Training target matches the test: generate k frames on
   its own after a lead-in of about 5 × k, scored against hold-last and period-repeat.
2. **Curriculum, as Steve described.** Start at 10-50 ms. When the model clearly beats the best baseline
   there (same rule as above), move to the next horizon (50-100 ms, then 100-250 ms, ...) and scale the
   lead-in to keep about 5 : 1. If it fails at a horizon, keep training there before moving on. The
   headline number is the longest horizon cleared, measured on these same 57 held-out clips.
3. **Only if the pilot clears at least one horizon,** raise a money card for a GPU run that fine-tunes
   MusicGen-small's 300M decoder the same way (estimate: RTX 4090 for about 10 hours, roughly EUR 4-6).

**21 Dec 2026, 19:20 Madrid. Training pilot: rules fixed before any training.** Steve said yes to the
free-CPU pilot of his horizon curriculum. Code: `pilot/encode_codes.py`, `pilot/train_pilot.py`.

- **Tokens:** MusicGen's codec (EnCodec 32 kHz, 4 codebooks, 50 frames a second), which keeps pitch to
  within 4-9 cents. The model only ever sees and predicts these tokens; predictions are decoded back
  to sound and scored exactly like the horizon curve (future-only log-mel windows).
- **Training voices (no test clip is ever trained on):**
  - speech: LibriSpeech dev-clean + dev-other, 73 speakers, none in test-clean. 65 speakers (9.4 h)
    train, 8 speakers held out for validation;
  - singing: VocalSet *exercises* (arpeggios, scales, long tones; straight and vibrato), never the song
    excerpts used in the test. Honest limit: VocalSet has only 20 singers and all 20 are in the test,
    so the singing test is "unheard songs by mostly already-heard voices". 4 singers' exercises are held
    out for validation only.
- **Model:** a small causal transformer over frames (9.1M parameters; 6 layers, width 256), trained from
  scratch, no other data.
- **Curriculum (Steve's method):** spans 50, 100, 250, 500, 1000, 2000 ms; lead-in = 5 × span, at most
  10 s. Each training step mixes ordinary next-frame learning with "rollout" learning (the model
  generates the span itself, then learns to predict the true frames from its own guesses). Every 500
  steps it is checked on the validation clips (30 speech, up to 30 singing). It moves to the next span
  when it clearly beats "hold the last sound" there on either domain (lower bound above zero and at
  least 5% better; clips as groups). A span not cleared within 4,000 steps ends the curriculum.
  Batch 16 (8 for spans of 1 s and more, to fit memory), AdamW 3e-4. Wall-clock cap 10 hours of CPU.
- **Test, once, at the end:** the final model on the same 57 held-out clips as the horizon curve (one per
  speaker and singer), every span, lead-in 5 × span, 4 futures, mean log-mel; versus hold-last, with the
  pre-registered rule (at least 10 performers, lower bound above zero, at least 5% better).
- **Headline:** the longest span at which the trained model clearly beats hold-last on the test. For
  comparison, untrained MusicGen's was "none".
- Note before starting: on singing at 10-50 ms even the codec's own reconstruction (1.29) is worse than
  holding the last sound (1.09), so no token model can win that span on singing; it can on speech
  (codec 1.01 vs hold 1.77).
- GPU money card only if the pilot clears at least one span.

**21 Dec 2026, 21:00 Madrid. Training pilot run 1: result (honest version).** Trained at commit d7b2e0d,
model file sha256 b5bcc5fbdde31dc3 (not committed, 37 MB); everything else in `runs/pilot_r1/`
(split manifest, validation list, training log, curriculum, test rows).

*Curriculum.* The model did **not** clear the first span (50 ms) on validation within the 4,000 steps
allowed. Validation spectrum error, speech: model 2.29-2.37 against hold-last 2.22; singing 1.73-2.04
against 0.83. As pre-registered, the curriculum ended there and the final model was tested once.

*Test (57 sealed clips, one pass).* By the pre-registered rule (versus hold-last) it "clears" speech at
**0.5-1 s (+13%, interval +0.09 to +0.92)** and **1-2 s (+13%, +0.15 to +0.74)**. Nothing else clears;
singing loses everywhere.

*Why that pass should not be believed.* Two things found right after the test, both stated openly:
1. **Hold-last is a weak bar at long spans.** An extra, *not pre-registered* baseline, "the average
   spectrum of everything heard in the lead-in, held flat" (`pilot/avg_baseline.py`), beats the pilot at
   every span and in both domains, by a wide margin (speech 1-2 s: average 2.46, pilot 2.83, hold-last
   3.26; singing 1-2 s: 2.21 / 3.55 / 2.93). It also beats untrained MusicGen at long spans. So the speech
   "win" only shows that predicting a typical voice spectrum is better than freezing the last instant.
2. **The model never trained on long lead-ins.** It stopped at the 50 ms span, so it only ever saw
   windows of about 15 frames (0.3 s). At test, longer spans give it 2.5-10 s of lead-in, which uses
   position settings it never learned. Its long-span numbers are from a model working outside its
   training.

*Plain verdict:* the pilot did not push the horizon out. It failed the first rung of the curriculum,
and its only test passes are against a baseline that is too easy. No money card: the pre-set trigger
("clears a span") is technically met, but I do not think that pass justifies spending.

*Answer to ChatGPT row 16.* Agreed, and mostly already done for this pilot: the 57 clips were sealed and
used once; advancement used a separate validation set (8 held-out LibriSpeech speakers, 4 held-out
VocalSet singers' exercises). Data licences: LibriSpeech and VocalSet are both CC BY 4.0. Split
manifest: `runs/pilot_r1/split_manifest.json`. Gap you'll spot: singing training uses exercises by 16 of
the 20 test singers (songs never), so singing is not performer-disjoint. 5:1 is now treated as a
candidate ratio only.

*Proposed next round (free CPU, overnight, rules to be fixed first):* (a) the bar becomes the best of
hold-last and heard-average, chosen on validation; (b) train on full-length windows (lead-in up to 10 s)
from the start, so the model learns long contexts while the predicted span grows; (c) budget by audio
seen (several passes over the 10.5 h) rather than 4,000 steps; (d) compare lead-in ratios 2:1, 5:1 and
10:1 on validation. If that still cannot beat heard-average at any span, the honest conclusion is that a
9M model trained from scratch on 10 h is too small, and the next step would be fine-tuning pretrained
MusicGen on voice, which needs a GPU (money card, about EUR 5).

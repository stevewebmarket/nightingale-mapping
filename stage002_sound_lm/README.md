# Stage 002: a tiny sound model (The Nightingale Theory, step 1)

**Goal:** copy the recipe that built today's text AI onto sound, at the
smallest useful size, and show it works.

Theory doc: *The Nightingale Theory* (Nightingales.ai Research, Stephen O'Connor, 18 Dec 2026).

| Text AI | This stage |
| --- | --- |
| Trillions of words | 40 clips of crickets (ESC-50, ~200 s) |
| Words cut into tokens | Each sound sample cut into one of 256 tokens (mu-law, 8 kHz: 8,000 tokens a second) |
| A transformer | The same: a small GPT-style transformer (`model.py`) |
| Predict the next word | Predict the next sound sample |
| Score: cross-entropy | Score: **bits per sample** on crickets it never heard. 8.000 = knows nothing; lower = more structure found |

## Run it

```bash
pip install torch numpy soundfile scipy matplotlib
python prepare_data.py                       # downloads 40 cricket clips, makes data/train.npy + data/val.npy
python train.py --preset tiny --steps 300    # laptop smoke test, CPU, a few minutes
python continue_sound.py --preset tiny --prompt-seconds 0.5 --seconds 0.5
```

The real run needs one rented GPU (roughly 1-3 hours, a few euros an hour):

```bash
python train.py --preset small --steps 20000
python continue_sound.py --preset small --prompt-seconds 3 --seconds 7
```

Outputs go to `runs/`: the training log (bits per sample over time), the model,
`*_prompt.wav` (what it heard), `*_continued.wav` (it carrying on) and a
waveform + spectrogram picture with a green line where the model takes over.

## Done when

1. Held-out bits per sample falls well below 8 and keeps falling as training runs (the chart).
2. Given 3 seconds of crickets it never heard, its continuation keeps chirping in rhythm and sounds like crickets.

## Honest limits of version 1

- Sample-by-sample prediction at 8 kHz is the simplest possible tokenizer.
  The small model sees about 0.5 s of context, so it can learn the chirp but
  only some of the rhythm. Next versions: a learned audio codec (fewer,
  richer tokens per second) so it hears several seconds at once, then
  relationships between sounds (intervals, timing, tension) as the units.
- 200 seconds of one species is tiny. It is a proof that the recipe transfers, not a result about harmony yet.

Data: ESC-50 by Karol J. Piczak, CC BY-NC 3.0 (non-commercial use).

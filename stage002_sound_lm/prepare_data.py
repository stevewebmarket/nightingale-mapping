"""Stage 002, step 1: get the sound and turn it into tokens.

Downloads the 40 'crickets' clips from the public ESC-50 dataset
(K. J. Piczak, CC BY-NC 3.0, https://github.com/karolpiczak/ESC-50),
resamples them to 8 kHz mono, and turns every sample into one of 256
tokens with mu-law encoding (the same trick WaveNet used).

That is the sound equivalent of cutting text into word pieces:
1 second of sound = 8,000 tokens.

Clips from ESC-50 fold 5 are held out for validation (sound the model
never hears in training).

Usage:  python prepare_data.py            (writes data/train.npy, data/val.npy)
        python prepare_data.py --category crickets --rate 8000
"""
import argparse
import csv
import io
import os
import urllib.request

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

BASE = "https://raw.githubusercontent.com/karolpiczak/ESC-50/master"
HERE = os.path.dirname(os.path.abspath(__file__))


def mulaw_encode(x, q=256):
    """Float audio in [-1, 1] -> integer tokens 0..q-1."""
    mu = q - 1
    x = np.clip(x, -1.0, 1.0)
    y = np.sign(x) * np.log1p(mu * np.abs(x)) / np.log1p(mu)
    return ((y + 1) / 2 * mu + 0.5).astype(np.int64)


def mulaw_decode(tokens, q=256):
    """Integer tokens 0..q-1 -> float audio in [-1, 1]."""
    mu = q - 1
    y = 2 * (np.asarray(tokens, dtype=np.float64) / mu) - 1
    return np.sign(y) * ((1 + mu) ** np.abs(y) - 1) / mu


def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", default="crickets")
    ap.add_argument("--rate", type=int, default=8000)
    ap.add_argument("--val-fold", type=int, default=5)
    args = ap.parse_args()

    raw_dir = os.path.join(HERE, "data", "raw", args.category)
    os.makedirs(raw_dir, exist_ok=True)

    meta = fetch(f"{BASE}/meta/esc50.csv").decode()
    rows = [r for r in csv.DictReader(io.StringIO(meta)) if r["category"] == args.category]
    print(f"{len(rows)} '{args.category}' clips in ESC-50")

    train, val = [], []
    for r in rows:
        path = os.path.join(raw_dir, r["filename"])
        if not os.path.exists(path):
            with open(path, "wb") as f:
                f.write(fetch(f"{BASE}/audio/{r['filename']}"))
        audio, sr = sf.read(path, dtype="float64")
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        g = np.gcd(sr, args.rate)
        audio = resample_poly(audio, args.rate // g, sr // g)
        peak = np.max(np.abs(audio))
        if peak < 1e-4:          # ESC-50 pads some clips with silence
            continue
        audio = audio / peak * 0.95
        tokens = mulaw_encode(audio)
        (val if int(r["fold"]) == args.val_fold else train).append(tokens)

    out = os.path.join(HERE, "data")
    np.save(os.path.join(out, "train.npy"), np.concatenate(train).astype(np.uint8))
    np.save(os.path.join(out, "val.npy"), np.concatenate(val).astype(np.uint8))
    with open(os.path.join(out, "info.txt"), "w") as f:
        f.write(f"category={args.category} rate={args.rate} "
                f"train_clips={len(train)} val_clips={len(val)}\n")
    print(f"train: {len(train)} clips, {sum(map(len, train)) / args.rate:.0f} s | "
          f"val: {len(val)} clips, {sum(map(len, val)) / args.rate:.0f} s")


if __name__ == "__main__":
    main()

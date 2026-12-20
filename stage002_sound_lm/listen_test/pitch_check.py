"""Do the tokenizers keep exact pitch and intervals?

  python pitch_check.py --items work/items.jsonl --n 20 --out results/pitch_check.json

Two checks, on the first N kept clips per domain (12 s windows, real voices):

1. MusicGen's codec (EnCodec 32 kHz, the 4 codebooks MusicGen uses):
   encode -> decode, then compare the pitch track of the original and the
   round-tripped audio frame by frame (voiced in both). Reports the median
   pitch error in cents, the share of frames within 50 cents (a quarter tone),
   and the median error of 100 ms pitch *intervals* (how much the melody's
   steps change).

2. The speech model's units (mhubert-25hz layer 11, 500 k-means units):
   they have no decoder here, so instead ask how much pitch the unit sequence
   pins down. For each unit, the spread (std, cents) of pitch across the
   frames that got that unit, compared with the spread of pitch overall
   (each clip's pitch centred on its own median first, so voice range does
   not count). Ratio near 1 = the units say almost nothing about pitch.

Pitch tracker: simple normalised autocorrelation, 40 ms frames, 10 ms hop,
70-1000 Hz, voiced if the peak is above 0.6. Rough but the same for both sides.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from common import NEED_S, cut, load_items, load_mono


def f0_track(x: np.ndarray, sr: int, hop_s=0.01, win_s=0.04, fmin=70, fmax=1000, thr=0.6) -> np.ndarray:
    hop, win = int(hop_s * sr), int(win_s * sr)
    fr = np.lib.stride_tricks.sliding_window_view(x, win)[::hop]
    lo, hi = int(sr / fmax), int(sr / fmin)
    e_thr = 0.05 * np.sqrt((fr ** 2).mean(axis=1)).max()
    nfft = 1 << (2 * win - 1).bit_length()
    out = np.full(len(fr), np.nan)
    for i, f in enumerate(fr):
        if np.sqrt((f ** 2).mean()) < e_thr:
            continue
        f = f - f.mean()
        spec = np.fft.rfft(f, nfft)
        ac = np.fft.irfft(np.abs(spec) ** 2)[:win]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] > thr:
            # parabolic interpolation for sub-sample lag
            a, b, c = ac[lag - 1], ac[lag], ac[lag + 1] if lag + 1 < len(ac) else ac[lag]
            d = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else 0.0
            if abs(d) < 1:
                out[i] = sr / (lag + d)
    out[~np.isfinite(out) | (out <= 0)] = np.nan
    return out


def cents(a, b):
    return 1200 * np.log2(a / b)


def codec_check(items, n, sr_out):
    from models import MusicGenScorer
    mg = MusicGenScorer()
    sr = mg.sr
    bw = min(mg.model.config.audio_encoder.target_bandwidths)
    res = {}
    for dom in ("speech", "singing"):
        errs, ivs, frames = [], [], 0
        for it in [i for i in items if i.domain == dom][:n]:
            x = cut(load_mono(it.source, sr), sr, it.start_s, NEED_S).astype(np.float32)
            import torch
            with torch.no_grad():
                enc = mg.model.audio_encoder.encode(torch.from_numpy(x)[None, None], bandwidth=bw)
                codes = enc.audio_codes[:, :, :mg.K]
                y = mg.model.audio_encoder.decode(codes, [None]).audio_values[0, 0].numpy()[:len(x)]
            fa, fb = f0_track(x, sr), f0_track(y, sr)
            m = min(len(fa), len(fb))
            fa, fb = fa[:m], fb[:m]
            v = np.isfinite(fa) & np.isfinite(fb)
            errs.append(np.abs(cents(fb[v], fa[v])))
            step = 10  # 100 ms intervals
            va = v[step:] & v[:-step]
            ia = cents(fa[step:][va], fa[:-step][va])
            ib = cents(fb[step:][va], fb[:-step][va])
            ivs.append(np.abs(ib - ia))
            frames += int(v.sum())
        e, iv = np.concatenate(errs), np.concatenate(ivs)
        res[dom] = {"clips": n, "voiced_frames": frames,
                    "median_pitch_error_cents": float(np.median(e)),
                    "share_within_50_cents": float(np.mean(e <= 50)),
                    "share_octave_errors": float(np.mean(e >= 600)),
                    "median_100ms_interval_error_cents": float(np.median(iv)),
                    "share_intervals_within_50_cents": float(np.mean(iv <= 50))}
        print("codec", dom, res[dom], flush=True)
    return res


def unit_check(items, n):
    from models import UnitLMScorer
    from unitlm_configs import CONFIGS
    sc = UnitLMScorer(CONFIGS["slam"])
    sr = sc.sr
    res = {}
    for dom in ("speech", "singing"):
        U, P = [], []
        for it in [i for i in items if i.domain == dom][:n]:
            x = cut(load_mono(it.source, sr), sr, it.start_s, NEED_S).astype(np.float32)
            u = sc.units(x)                       # 25 per second
            f = f0_track(x, sr, hop_s=0.04, win_s=0.04)   # one pitch per unit frame
            m = min(len(u), len(f))
            u, f = u[:m], f[:m]
            v = np.isfinite(f)
            if v.sum() < 5:
                continue
            c = cents(f[v], np.median(f[v]))      # centre on this clip's own pitch
            U.append(u[v]); P.append(c)
        U, P = np.concatenate(U), np.concatenate(P)
        overall = float(P.std())
        within = []
        for k in np.unique(U):
            sel = P[U == k]
            if len(sel) >= 5:
                within.append((len(sel), sel.var()))
        w = np.array(within)
        pooled = float(np.sqrt((w[:, 0] * w[:, 1]).sum() / w[:, 0].sum()))
        res[dom] = {"clips": n, "voiced_frames": int(len(P)), "units_seen": int(len(np.unique(U))),
                    "overall_pitch_spread_cents": overall,
                    "pitch_spread_within_a_unit_cents": pooled,
                    "ratio_within_to_overall": pooled / overall}
        print("units", dom, res[dom], flush=True)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", required=True)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    items = [i for i in load_items(a.items) if not i.excluded]
    out = {"codec_musicgen": codec_check(items, a.n, None), "units_slam": unit_check(items, a.n)}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=2))

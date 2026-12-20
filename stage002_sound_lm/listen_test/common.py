"""Shared audio helpers for the longer-listening test.

Everything here is model-free: loading, resampling, the four listening
conditions, and the repeat filter. See ../LOG.md for why each choice was made.
"""
from __future__ import annotations

import json
import zlib
from dataclasses import dataclass, asdict
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

# ---- fixed design numbers (pre-registered in ../LOG.md) -------------------
EARLY_S = 9.0      # the earlier part of the long context
LAST_S = 1.0       # the final second every condition shares
TARGET_S = 2.0     # the hidden continuation that is scored
CHUNK_S = 1.0      # shuffle unit for condition 3
XFADE_S = 0.02     # crossfade at every chunk join (all conditions)
NEED_S = EARLY_S + LAST_S + TARGET_S
REPEAT_THRESHOLD = 0.75   # max log-mel correlation allowed between target and earlier audio
CONDITIONS = ("c1_last1s", "c2_last10s", "c3_shuffled", "c4_swapped", "c5_rotated")


def load_mono(path: str | Path, sr: int) -> np.ndarray:
    x, s = sf.read(str(path), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if s != sr:
        g = gcd(int(s), int(sr))
        x = resample_poly(x, sr // g, int(s) // g).astype(np.float32)
    return x


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-12)


def join_chunks(chunks: list[np.ndarray], sr: int) -> np.ndarray:
    """Join chunks end to end with a 10 ms fade-out / 10 ms fade-in at each join.

    Length is unchanged. Every condition with an earlier context (in order,
    shuffled or swapped) gets exactly the same joins, so clicks at joins
    cannot favour one condition over another.
    """
    half = int(round(XFADE_S * sr / 2))
    out = []
    for i, ch in enumerate(chunks):
        ch = ch.astype(np.float32).copy()
        if half > 1 and len(ch) > 2 * half:
            ramp = np.sin(np.linspace(0, np.pi / 2, half, dtype=np.float32)) ** 2
            if i > 0:
                ch[:half] *= ramp
            if i < len(chunks) - 1:
                ch[-half:] *= ramp[::-1]
        out.append(ch)
    return np.concatenate(out)


def derangement(n: int, rng: np.random.Generator) -> np.ndarray:
    while True:
        p = rng.permutation(n)
        if n < 2 or np.all(p != np.arange(n)):
            return p


def make_early(early: np.ndarray, sr: int, mode: str, rng: np.random.Generator) -> np.ndarray:
    """Cut the earlier 9 s into 1 s chunks and rejoin: in order, or shuffled."""
    c = int(round(CHUNK_S * sr))
    chunks = [early[i * c:(i + 1) * c] for i in range(int(round(EARLY_S / CHUNK_S)))]
    if mode == "shuffled":
        chunks = [chunks[i] for i in derangement(len(chunks), rng)]
    elif mode == "rotated":  # review point 2: same pieces, same order, one real break
        k = int(rng.integers(1, len(chunks)))
        chunks = chunks[k:] + chunks[:k]
    return join_chunks(chunks, sr)


@dataclass
class Item:
    item_id: str
    domain: str            # "speech" or "singing"
    performer: str
    source: str            # main recording path
    start_s: float         # where the 12 s window starts in the main recording
    swap_source: str       # other recording by the same performer
    swap_start_s: float
    swap_relation: str     # e.g. "other chapter", "other song"
    repeat_score: float    # max log-mel correlation, target vs earlier 9 s
    excluded: bool
    exclude_reason: str = ""
    pitch_hz: float = 0.0        # main lead-in, rough median pitch
    swap_pitch_hz: float = 0.0
    onset_rate: float = 0.0      # main lead-in, onsets per second
    swap_onset_rate: float = 0.0


def cut(x: np.ndarray, sr: int, start_s: float, dur_s: float) -> np.ndarray:
    a = int(round(start_s * sr))
    return x[a:a + int(round(dur_s * sr))]


def build_conditions(item: Item, sr: int, seed: int = 0) -> dict:
    """Return the shared final block and the four earlier-context variants.

    final  = last 1 s + hidden 2 s target (identical for every condition)
    early  = None (c1) or a 9 s waveform (c2 in order, c3 shuffled, c4 swapped)
    Models encode the last 1 s on its own (context) and last 1 s + target
    together (target units only), so scored units are identical across
    conditions and context units never depend on the hidden target.
    """
    rng = np.random.default_rng(zlib.crc32(f"{item.item_id}|{seed}".encode()))
    x = load_mono(item.source, sr)
    w = cut(x, sr, item.start_s, NEED_S)
    e = int(round(EARLY_S * sr))
    early, final = w[:e], w[e:]
    sw = cut(load_mono(item.swap_source, sr), sr, item.swap_start_s, EARLY_S)
    sw = sw * (rms(early) / rms(sw))  # loudness-match the swapped lead-in
    return {
        "final": final.astype(np.float32),
        "last_samples": int(round(LAST_S * sr)),
        "early": {
            "c1_last1s": None,
            "c2_last10s": make_early(early, sr, "ordered", rng),
            "c3_shuffled": make_early(early, sr, "shuffled", rng),
            "c4_swapped": make_early(sw.astype(np.float32), sr, "ordered", rng),
            "c5_rotated": make_early(early, sr, "rotated", rng),
        },
    }


# ---- repeat filter ----------------------------------------------------------

def log_mel(x: np.ndarray, sr: int, n_mels: int = 64, hop_s: float = 0.01, win_s: float = 0.025) -> np.ndarray:
    hop, win = int(sr * hop_s), int(sr * win_s)
    nfft = 1 << (win - 1).bit_length()
    if len(x) < win:
        x = np.pad(x, (0, win - len(x)))
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::hop] * np.hanning(win)
    spec = np.abs(np.fft.rfft(frames, nfft)) ** 2
    # triangular mel filterbank
    def hz2mel(f): return 2595 * np.log10(1 + f / 700)
    def mel2hz(m): return 700 * (10 ** (m / 2595) - 1)
    pts = mel2hz(np.linspace(hz2mel(50), hz2mel(sr / 2), n_mels + 2))
    bins = np.floor((nfft + 1) * pts / sr).astype(int)
    fb = np.zeros((n_mels, nfft // 2 + 1))
    for m in range(1, n_mels + 1):
        l, c, r = bins[m - 1], bins[m], bins[m + 1]
        if c > l: fb[m - 1, l:c] = (np.arange(l, c) - l) / (c - l)
        if r > c: fb[m - 1, c:r] = (r - np.arange(c, r)) / (r - c)
    return np.log(spec @ fb.T + 1e-8).T  # (n_mels, frames)


def repeat_score(window: np.ndarray, sr: int) -> float:
    """Max correlation between the 2 s target and any 2 s stretch of the earlier 9 s.

    High means the continuation largely repeats something the long context
    already contains, which would let a model 'copy' rather than anticipate.
    """
    m = log_mel(window, sr)
    m = (m - m.mean(axis=1, keepdims=True)) / (m.std(axis=1, keepdims=True) + 1e-6)
    fps = 100
    e0, e1 = 0, int(EARLY_S * fps)
    t0 = int((EARLY_S + LAST_S) * fps)
    L = int(TARGET_S * fps)
    L = min(L, m.shape[1] - t0)
    tgt = m[:, t0:t0 + L].ravel()
    tgt = (tgt - tgt.mean()) / (tgt.std() + 1e-6)
    best = -1.0
    for s in range(e0, e1 - L + 1, 5):  # 50 ms steps
        p = m[:, s:s + L].ravel()
        p = (p - p.mean()) / (p.std() + 1e-6)
        best = max(best, float(np.dot(tgt, p) / len(tgt)))
    return best


def pitch_and_rate(x: np.ndarray, sr: int) -> tuple[float, float]:
    """Rough median pitch (Hz, voiced frames only) and onset rate (per s).

    Used only to REPORT how well the swapped lead-in matches key and tempo
    (review 1, controls). Simple autocorrelation pitch, spectral-flux onsets.
    """
    hop, win = int(0.01 * sr), int(0.04 * sr)
    fr = np.lib.stride_tricks.sliding_window_view(x, win)[::hop]
    f0s = []
    lo, hi = int(sr / 1000), int(sr / 70)
    e_thr = 0.1 * np.sqrt((fr ** 2).mean(axis=1)).max()
    for f in fr[::2]:
        if np.sqrt((f ** 2).mean()) < e_thr:
            continue
        f = f - f.mean()
        ac = np.correlate(f, f, "full")[win - 1:]
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] > 0.5 * ac[0]:
            f0s.append(sr / lag)
    m = log_mel(x, sr)
    flux = np.maximum(np.diff(m, axis=1), 0).sum(axis=0)
    thr = flux.mean() + flux.std()
    cand = np.nonzero((flux[1:-1] > thr) & (flux[1:-1] >= flux[:-2]) & (flux[1:-1] > flux[2:]))[0]
    peaks, last = 0, -10**9
    for c in cand:  # at most one onset per 150 ms
        if c - last >= 15:
            peaks, last = peaks + 1, c
    return (float(np.median(f0s)) if f0s else 0.0), float(peaks / (len(x) / sr))


def save_items(items: list[Item], path: str | Path) -> None:
    Path(path).write_text("\n".join(json.dumps(asdict(i)) for i in items) + "\n")


def load_items(path: str | Path) -> list[Item]:
    return [Item(**json.loads(l)) for l in Path(path).read_text().splitlines() if l.strip()]

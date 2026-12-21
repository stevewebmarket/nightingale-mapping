"""Horizon curve: how far ahead can we still predict the voice, and how well?

  python horizon.py --items work/items.jsonl --out work/horizon.jsonl [--limit N] [--n 4]
  python horizon.py --analyse work/horizon.jsonl --out results/horizon.md

Steve, 21 Dec 2026: "find what size is actually perfect, then gradually increase
duration while holding perfection, or as close as you can". Rules fixed in
../LOG.md before any score was seen.

Clips: one per performer (the first kept clip in items.jsonl): 37 speakers, 20 singers.
After the cut, the true 2 s target is hidden. Every predictor only gets audio before
the cut. Nothing hidden is ever fed back (no teacher forcing).

Predictors
  model_L<s> MusicGen-small, heard the last <s> seconds (0.1, 1, 3, 10) of the real, unspliced
             recording, generates N futures by itself. model_L10 is the headline model.
  lpc        linear prediction (order 32 at 16 kHz, fitted on the last 64 ms), run forward
  period     repeat the last pitch period (or the last 20 ms when unvoiced) over and over
  hold       hold the last heard sound still: last log-mel frame and last pitch (features only)
  codec_ceiling  the true target passed through MusicGen's codec: the best MusicGen could ever
                 score (a reference, never a competitor)

The model's point forecast: mean waveform of the N futures (for waveform SNR), mean log-mel
(for spectrum), median pitch over futures voiced in at least half (for pitch).

Horizon bins after the cut (ms): 0-1, 1-10, 10-50, 50-100, 100-250, 250-500, 500-1000, 1000-2000.
Metrics per bin (16 kHz):
  snr_db    waveform signal-to-error ratio, dB (higher better; 0 dB = no better than silence)
  mel       mean absolute log-mel error, 64 bands, 25 ms windows every 10 ms (lower better)
  cents     median absolute pitch error where both are voiced (lower better)
"""
from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from math import gcd
from pathlib import Path

import numpy as np
from scipy.linalg import solve_toeplitz
from scipy.signal import resample_poly

from common import EARLY_S, LAST_S, NEED_S, cut as cut_s, load_items, load_mono, log_mel
from pitch_check import f0_track

SR = 16000
EDGES_MS = (0, 1, 10, 50, 100, 250, 500, 1000, 2000)
BINS = [f"{a}-{b}ms" for a, b in zip(EDGES_MS[:-1], EDGES_MS[1:])]
LPC_ORDER, LPC_FIT_S = 32, 0.064
HOP, WIN = 160, 400           # 10 ms hop, 25 ms window at 16 kHz
N_BOOT, SEED = 10_000, 0
LEADINS = (0.1, 1.0, 3.0, 10.0)   # seconds heard before the cut (30 s needs longer recordings)
NEAR_PERFECT_DB = 20.0        # error energy 1% of the signal
MIN_PERF = 10                 # fewest performers for a "clearly beats" call (added after run 1, see LOG.md)


def rs(x, a, b):
    g = gcd(a, b)
    return resample_poly(x, b // g, a // g).astype(np.float32)


# ---------------------------------------------------------------- baselines
def lpc_forecast(ctx: np.ndarray, n: int) -> np.ndarray:
    seg = ctx[-int(LPC_FIT_S * SR):].astype(np.float64) * np.hanning(int(LPC_FIT_S * SR))
    r = np.correlate(seg, seg, "full")[len(seg) - 1:len(seg) + LPC_ORDER]
    if r[0] <= 0:
        return np.zeros(n, np.float32)
    r[0] *= 1 + 1e-6
    a = solve_toeplitz(r[:LPC_ORDER], r[1:LPC_ORDER + 1])   # x[t] ~ sum a_k x[t-k]
    buf = list(ctx[-LPC_ORDER:].astype(np.float64))
    out = np.empty(n)
    for t in range(n):
        v = float(np.dot(a, buf[::-1][:LPC_ORDER]))
        out[t] = v
        buf.append(v)
        buf.pop(0)
    lim = 4 * np.abs(ctx).max() + 1e-6          # a runaway filter is clipped, not trusted
    return np.clip(out, -lim, lim).astype(np.float32)


def period_forecast(ctx: np.ndarray, n: int) -> np.ndarray:
    f = f0_track(ctx[-int(0.08 * SR):], SR)
    f = f[np.isfinite(f)]
    p = int(round(SR / f[-1])) if len(f) else int(0.02 * SR)
    reps = int(np.ceil(n / p)) + 1
    return np.tile(ctx[-p:], reps)[:n].astype(np.float32)


# ---------------------------------------------------------------- metrics
MEL_FLOOR = 1e-4   # power floor, relative to the mean mel power of the last heard second (-40 dB)


def frames_after_cut(full: np.ndarray, cut: int, ref: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """log-mel and pitch for 25 ms windows every 10 ms starting exactly at the cut, so no
    window contains heard audio (ChatGPT horizon audit). Centres at 12.5, 22.5, ... ms; the
    0-1 and 1-10 ms bins therefore have waveform scores only."""
    start = cut                      # first window covers cut..cut+25 ms (future only), centre 12.5 ms
    seg = full[start:]
    m = log_mel(seg, SR)             # (64, frames), 25 ms windows every 10 ms
    # Floor near-silence at -40 dB below the last heard second, so silent frames cannot
    # dominate the error with log(1e-8) values (bug found in the first 5 clips, see LOG.md).
    r = full[max(0, cut - SR):cut] if ref is None else ref
    p_ref = np.exp(log_mel(r, SR)).mean()
    m = np.log(np.exp(m) + MEL_FLOOR * p_ref)
    f0 = f0_track(seg, SR, hop_s=0.01, win_s=0.025)
    k = min(m.shape[1], len(f0))
    return m[:, :k], f0[:k]


def centre_ms(k: int) -> float:
    return 12.5 + 10.0 * k


def bin_of(ms: float) -> str | None:
    for b, (a, z) in zip(BINS, zip(EDGES_MS[:-1], EDGES_MS[1:])):
        if a < ms <= z:
            return b
    return None


def score_one(truth, pred_wav, ctx, mel_true, f0_true, mel_pred, f0_pred) -> dict:
    out = {}
    for b, (a, z) in zip(BINS, zip(EDGES_MS[:-1], EDGES_MS[1:])):
        i0, i1 = int(a * SR / 1000), int(z * SR / 1000)
        r = {}
        if pred_wav is not None:
            e = np.sum((truth[i0:i1] - pred_wav[i0:i1]) ** 2) + 1e-12
            r["snr_db"] = float(10 * np.log10(np.sum(truth[i0:i1] ** 2) / e + 1e-12))
        ks = [k for k in range(mel_true.shape[1]) if bin_of(centre_ms(k)) == b]
        if ks and mel_pred is not None:
            r["mel"] = float(np.mean(np.abs(mel_pred[:, ks] - mel_true[:, ks])))
        if ks and f0_pred is not None:
            ft, fp = f0_true[ks], f0_pred[ks]
            v = np.isfinite(ft) & np.isfinite(fp)
            if v.any():
                r["cents"] = float(np.median(np.abs(1200 * np.log2(fp[v] / ft[v]))))
                r["voiced_frames"] = int(v.sum())
        out[b] = r
    return out


# ---------------------------------------------------------------- MusicGen
class Futures:
    def __init__(self, n: int, seed: int = 0):
        import torch
        from transformers import AutoProcessor, MusicgenForConditionalGeneration
        self.torch = torch
        self.model = MusicgenForConditionalGeneration.from_pretrained("facebook/musicgen-small").eval()
        self.proc = AutoProcessor.from_pretrained("facebook/musicgen-small")
        self.sr = self.model.config.audio_encoder.sampling_rate
        self.fps = 50
        self.n, self.seed = n, seed

    def generate(self, ctx32: np.ndarray, seconds: float) -> np.ndarray:
        """N futures (n, samples at 32 kHz) that start exactly at the cut."""
        t = self.torch
        t.manual_seed(self.seed)
        inp = self.proc(audio=[ctx32] * self.n, sampling_rate=self.sr, text=[""] * self.n,
                        return_tensors="pt", padding=True)
        n_ctx = int(round(len(ctx32) / self.sr * self.fps))
        with t.no_grad():
            audio = self.model.generate(**inp, do_sample=True, guidance_scale=1.0,
                                        max_new_tokens=n_ctx + int(seconds * self.fps) + 4)
        a = audio[:, 0].numpy()
        need = int(seconds * self.sr)
        cont = a[:, len(ctx32):len(ctx32) + need]
        if cont.shape[1] < need:
            raise RuntimeError(f"MusicGen gave {a.shape[1]} samples, needed {len(ctx32) + need}")
        return cont

    def codec(self, x32: np.ndarray) -> np.ndarray:
        t = self.torch
        with t.no_grad():
            enc = self.model.audio_encoder.encode(t.from_numpy(x32)[None, None], bandwidth=min(self.model.config.audio_encoder.target_bandwidths))
            y = self.model.audio_encoder.decode(enc.audio_codes[:, :, :4], [None]).audio_values
        return y[0, 0].numpy()[:len(x32)]


def manifest(items_path, n, fut) -> dict:
    """Bind every row to what produced it (ChatGPT horizon audit); a resume must match."""
    import hashlib
    import subprocess
    here = Path(__file__).parent
    def git(*a):
        return subprocess.run(["git", *a], cwd=here, capture_output=True, text=True).stdout.strip()
    return {"code_commit": git("rev-parse", "HEAD"),
            "code_dirty": bool(git("status", "--porcelain", "--untracked-files=no", "--", ".")),
            "musicgen_revision": getattr(fut.model.config, "_commit_hash", None) or _snapshot("facebook/musicgen-small"),
            "items_sha256": hashlib.sha256(Path(items_path).read_bytes()).hexdigest()[:16],
            "config": {"n": n, "leadins": LEADINS, "edges_ms": EDGES_MS, "lpc": [LPC_ORDER, LPC_FIT_S],
                       "mel_floor": MEL_FLOOR, "hop_win": [HOP, WIN], "guidance": 1.0, "seed": fut.seed}}


def _snapshot(repo):
    try:
        from huggingface_hub import scan_cache_dir
        for r in scan_cache_dir().repos:
            if r.repo_id == repo:
                return sorted(rv.commit_hash for rv in r.revisions)[0]
    except Exception:
        return None


def run(items_path, out_path, n, limit):
    items = [i for i in load_items(items_path) if not i.excluded]
    seen, picks = set(), []
    for i in items:
        if i.performer not in seen:
            seen.add(i.performer)
            picks.append(i)
    picks = picks[:limit]
    out = Path(out_path)
    fut = Futures(n)
    info = manifest(items_path, n, fut)
    if info["code_dirty"]:
        raise SystemExit("commit the code first: rows must be bound to a commit")
    done = set()
    if out.exists():
        for l in out.read_text().splitlines():
            r = json.loads(l)
            if r.get("run") != info:
                raise SystemExit(f"{out} was made by a different run; start a new file.\n old {r.get('run')}\n new {info}")
            done.add(r["item_id"])
    with out.open("a") as fh:
        for j, it in enumerate(picks):
            if it.item_id in done:
                continue
            t0 = time.time()
            w = cut_s(load_mono(it.source, fut.sr), fut.sr, it.start_s, NEED_S)   # real, unspliced audio
            cut32 = int(round((EARLY_S + LAST_S) * fut.sr))
            ctx10_32, target32 = w[:cut32], w[cut32:]
            w16 = rs(w, fut.sr, SR)                      # resample the whole window once, then split,
            cut = int(round((EARLY_S + LAST_S) * SR))    # so there is no resampling edge at the cut
            ctx10, truth = w16[:cut], w16[cut:]
            ntar = len(truth)
            tail32 = ctx10_32[-fut.sr // 10:]            # 100 ms of real context, to resample continuations

            def after_cut16(cont32):                     # continuation at 16 kHz, resampled with real context in front
                y = rs(np.concatenate([tail32, cont32]), fut.sr, SR)
                return y[SR // 10:SR // 10 + ntar]
            mel_t, f0_t = frames_after_cut(np.concatenate([ctx10, truth]), cut)
            row = {"item_id": it.item_id, "domain": it.domain, "performer": it.performer, "n": n, "run": info, "scores": {}}

            def add(name, wav=None, mel=None, f0=None):
                row["scores"][name] = score_one(truth, wav, ctx10, mel_t, f0_t, mel, f0)

            def feats(w):
                return frames_after_cut(np.concatenate([ctx10, w]), cut)

            for name, w in (("lpc", lpc_forecast(ctx10, ntar)), ("period", period_forecast(ctx10, ntar))):
                m, f = feats(w)
                add(name, w, m, f)
            # hold: repeat the last heard log-mel frame and the last voiced pitch
            m_ctx, f_ctx = frames_after_cut(ctx10, cut - int(0.1 * SR), ref=ctx10[-SR:])   # last 100 ms
            last_mel = m_ctx[:, -1]                                         # last full window before the cut
            fv = f_ctx[np.isfinite(f_ctx)]
            add("hold", None, np.repeat(last_mel[:, None], mel_t.shape[1], 1),
                np.full(len(f0_t), fv[-1] if len(fv) else np.nan))
            cw = after_cut16(fut.codec(np.concatenate([ctx10_32, target32]))[len(ctx10_32):])
            m, f = feats(cw)
            add("codec_ceiling", cw, m, f)
            for L in LEADINS:
                name, ctx32 = f"model_L{L:g}", ctx10_32[-int(round(L * fut.sr)):]
                futs = np.stack([after_cut16(c) for c in fut.generate(ctx32, 2.0)])
                fm = [feats(w) for w in futs]
                mel_mean = np.mean([a for a, _ in fm], axis=0)
                f0s = np.stack([b for _, b in fm])
                vote = np.isfinite(f0s).sum(0) >= max(1, n // 2)
                f0_med = np.where(vote, np.nanmedian(np.where(np.isfinite(f0s), f0s, np.nan), 0), np.nan)
                add(name, futs.mean(0), mel_mean, f0_med)
                # also each future on its own (exploratory, not in the verdict)
                row["scores"][name + "_single"] = {
                    b: {k: float(np.mean([score_one(truth, w, ctx10, mel_t, f0_t, a, f)[b].get(k, np.nan)
                                          for w, (a, f) in zip(futs, fm)]))
                        for k in ("snr_db", "mel")} for b in BINS}
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            s = row["scores"]
            print(f"[{j+1}/{len(picks)}] {it.item_id} mel@250-500: " +
                  " ".join(f"L{L:g}={s[f'model_L{L:g}']['250-500ms'].get('mel', 0):.2f}" for L in LEADINS) +
                  f" hold={s['hold']['250-500ms'].get('mel', 0):.2f} "
                  f"snr@1-10: lpc={s['lpc']['1-10ms']['snr_db']:.1f} L10={s['model_L10']['1-10ms']['snr_db']:.1f} "
                  f"({time.time()-t0:.0f}s)", flush=True)


# ---------------------------------------------------------------- analysis
HIGHER_BETTER = {"snr_db": True, "mel": False, "cents": False}
BASELINES = ("lpc", "period", "hold")


def analyse(path, out_md):
    rows = [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]
    rng = np.random.default_rng(SEED)
    md, res = [], {}
    for dom in ("speech", "singing"):
        rs_ = [r for r in rows if r["domain"] == dom]
        if not rs_:
            continue
        perfs = sorted({r["performer"] for r in rs_})
        def per_perf(name, b, k):
            acc = defaultdict(list)
            for r in rs_:
                v = r["scores"].get(name, {}).get(b, {}).get(k)
                if v is not None and np.isfinite(v):
                    acc[r["performer"]].append(v)
            return {p: float(np.mean(v)) for p, v in acc.items()}
        md += [f"## {dom}: {len(rs_)} clips, {len(perfs)} performers", ""]
        res[dom] = {}
        for k in ("snr_db", "mel", "cents"):
            hb = HIGHER_BETTER[k]
            names = [f"model_L{L:g}" for L in LEADINS] + ["lpc", "period", "hold", "codec_ceiling"]
            md += [f"### {k}", "", "| horizon | " + " | ".join(names) + " | best baseline | model_L10 vs it (95% CI) | performers | clearly beats? |",
                   "|" + "---|" * (len(names) + 5)]
            res[dom][k] = {}
            for b in BINS:
                means = {nm: (np.mean(list(per_perf(nm, b, k).values())) if per_perf(nm, b, k) else np.nan) for nm in names}
                # choose the best baseline on exactly the performers the model is compared on
                # (ChatGPT horizon audit response): the intersection of model_L10 and each baseline
                pm = per_perf("model_L10", b, k)
                cands = {}
                for nm in BASELINES:
                    pb = per_perf(nm, b, k)
                    common = sorted(set(pm) & set(pb))
                    if common:
                        cands[nm] = (common, np.mean([pb[p] for p in common]), pb)
                if not cands:
                    continue
                pick = max if hb else min
                best = pick(cands, key=lambda nm: cands[nm][1])
                common, _, pb = cands[best]
                d = np.array([(pm[p] - pb[p]) if hb else (pb[p] - pm[p]) for p in common])   # >0 = model better
                if len(d) == 0:
                    continue
                boots = d[rng.integers(0, len(d), (N_BOOT, len(d)))].mean(1)
                lo, hi = np.percentile(boots, [2.5, 97.5])
                gain = d.mean()
                base_mean = np.mean([pb[p] for p in common])
                rel = gain if hb else gain / max(abs(base_mean), 1e-9)
                clear = bool(len(common) >= MIN_PERF and lo > 0 and (rel >= 1.0 if hb else rel >= 0.05))
                res[dom][k][b] = {"means": means, "best_baseline": best, "gain": gain, "lo": lo, "hi": hi,
                                  "clear": clear, "n_perf": len(common)}
                unit = " dB" if hb else ""
                md.append(f"| {b} | " + " | ".join(f"{means[nm]:.2f}" for nm in names) +
                          f" | {best} | {gain:+.2f}{unit} ({lo:+.2f} to {hi:+.2f}) | {len(common)} | {'YES' if clear else 'no'} |")
            wins = [b for b in BINS if res[dom][k].get(b, {}).get("clear")]
            res[dom][k]["headline"] = wins[-1] if wins else None
            md += ["", f"**Longest horizon where MusicGen (10 s heard) clearly beats the best simple baseline on {k}: "
                       f"{wins[-1] if wins else 'none'}**", ""]
        # near-perfect
        for nm in ("lpc", "period", "model_L10", "codec_ceiling"):
            ok = [b for b in BINS if np.mean(list(per_perf(nm, b, "snr_db").values()) or [np.nan]) >= NEAR_PERFECT_DB]
            md.append(f"- Near-perfect (waveform SNR >= {NEAR_PERFECT_DB:.0f} dB) for {nm}: {', '.join(ok) or 'never'}")
        md.append("")
        # lead-in sweep: does hearing more help, per horizon? (log-mel error)
        md += ["### Lead-in sweep (MusicGen), log-mel error; gain of each step up, 95% CI", "",
               "| horizon | " + " | ".join(f"{L:g} s" for L in LEADINS) + " | " +
               " | ".join(f"{a:g}->{b:g} s" for a, b in zip(LEADINS[:-1], LEADINS[1:])) +
               " | lead-in where more stops helping | ratio lead-in : horizon |",
               "|" + "---|" * (2 * len(LEADINS) + 2)]
        res[dom]["leadin"] = {}
        for b in BINS:
            pp = [per_perf(f"model_L{L:g}", b, "mel") for L in LEADINS]
            common = sorted(set.intersection(*[set(p) for p in pp]))
            if not common:
                continue
            steps, sat = [], None
            for i in range(len(LEADINS) - 1):
                d = np.array([pp[i][p] - pp[i + 1][p] for p in common])     # >0 = longer lead-in better
                boots = d[rng.integers(0, len(d), (N_BOOT, len(d)))].mean(1)
                lo, hi = np.percentile(boots, [2.5, 97.5])
                steps.append((d.mean(), lo, hi))
            for i in range(len(LEADINS)):
                if all(st[1] <= 0 for st in steps[i:]):
                    sat = LEADINS[i]
                    break
            hz = EDGES_MS[BINS.index(b) + 1] / 1000
            res[dom]["leadin"][b] = {"steps": steps, "saturates_at_s": sat}
            md.append(f"| {b} | " + " | ".join(f"{np.mean([p[c] for c in common]):.3f}" for p in pp) + " | " +
                      " | ".join(f"{g:+.3f} ({lo:+.3f} to {hi:+.3f})" for g, lo, hi in steps) +
                      (f" | {sat:g} s | {sat / hz:.1f} : 1 |" if sat is not None else " | (still helping at 10 s) | - |"))
        md.append("")
    Path(out_md).parent.mkdir(parents=True, exist_ok=True)
    Path(out_md).write_text("\n".join(md))
    Path(out_md).with_suffix(".json").write_text(json.dumps(res, indent=1, default=float))
    print("\n".join(md))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--items")
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--analyse")
    a = ap.parse_args()
    if a.analyse:
        analyse(a.analyse, a.out)
    else:
        run(a.items, a.out, a.n, a.limit)

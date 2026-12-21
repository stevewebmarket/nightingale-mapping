"""Training pilot: Steve's horizon curriculum on pitch-keeping codec tokens (free CPU).

  python train_pilot.py --codes codes/ --val-list val.txt --items ../listen_test/work/items.jsonl --out run/

Rules are fixed in ../LOG.md ("Training pilot") before training. In short:
  * tokens: MusicGen's EnCodec (32 kHz, 4 codebooks, 50 frames/s), which keep pitch to a few cents;
  * model: a small causal transformer over frames (about 9M parameters), trained from scratch on
    real voices only (LibriSpeech dev speakers, VocalSet exercises; no test clip is ever trained on);
  * curriculum: spans 50, 100, 250, 500, 1000, 2000 ms; lead-in = 5 x span (at most 10 s).
    Train on a span until the model clearly beats "hold the last sound" on the VALIDATION clips,
    then move to the next span. A span that is not cleared within MAX_STEPS ends the curriculum;
  * training mixes ordinary next-frame learning with "rollout" learning: the model generates the
    span by itself, then learns to predict the true frames from its own guesses (so it practises
    predicting without being fed the answer);
  * the 57 held-out test clips are scored once, at the end, for every span.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "listen_test"))
from common import EARLY_S, LAST_S, NEED_S, cut as cut_s, load_items, load_mono  # noqa: E402
from horizon import SR, frames_after_cut, rs, score_one, BINS, EDGES_MS  # noqa: E402

FPS, K, V = 50, 4, 2048
SPANS_MS = (50, 100, 250, 500, 1000, 2000)
RATIO, MAX_LEAD_S = 5, 10.0
MAX_STEPS, CHUNK = 4000, 500          # per span; validate every CHUNK steps
BATCH, LR, WARMUP = 16, 3e-4, 200
BIG_SPAN_MS, BIG_BATCH = 1000, 8          # smaller batch from 1 s up, to fit in memory
WALL_CAP_S = 10 * 3600
N_FUT = 4                             # futures per clip; point forecast = mean log-mel (as in horizon.py)
MIN_N, N_BOOT = 10, 10_000


def lead_s(span_ms):
    return min(MAX_LEAD_S, RATIO * span_ms / 1000)


def bin_for(span_ms):
    i = EDGES_MS.index(span_ms)
    return BINS[i - 1]


# ---------------------------------------------------------------- model
class Block(nn.Module):
    def __init__(self, d, heads):
        super().__init__()
        self.h = heads
        self.n1, self.n2 = nn.LayerNorm(d), nn.LayerNorm(d)
        self.qkv, self.o = nn.Linear(d, 3 * d), nn.Linear(d, d)
        self.ff = nn.Sequential(nn.Linear(d, 4 * d), nn.GELU(), nn.Linear(4 * d, d))
        self.drop = nn.Dropout(0.1)

    def forward(self, x, cache=None):
        B, T, D = x.shape
        q, k, v = self.qkv(self.n1(x)).view(B, T, 3, self.h, D // self.h).permute(2, 0, 3, 1, 4)
        if cache is not None:                      # incremental decoding: append to stored keys/values
            if "k" in cache:
                k, v = torch.cat([cache["k"], k], 2), torch.cat([cache["v"], v], 2)
            cache["k"], cache["v"] = k, v
        causal = cache is None or T > 1
        y = F.scaled_dot_product_attention(q, k, v, is_causal=causal and k.shape[2] == T,
                                           dropout_p=0.1 if self.training else 0.0)
        x = x + self.drop(self.o(y.transpose(1, 2).reshape(B, T, D)))
        return x + self.drop(self.ff(self.n2(x)))


class FrameLM(nn.Module):
    def __init__(self, d=256, layers=6, heads=8, max_t=640):
        super().__init__()
        self.emb = nn.ModuleList([nn.Embedding(V, d) for _ in range(K)])
        self.pos = nn.Embedding(max_t, d)
        self.blocks = nn.ModuleList([Block(d, heads) for _ in range(layers)])
        self.norm = nn.LayerNorm(d)
        self.head = nn.Linear(d, K * V)
        self.max_t = max_t

    def forward(self, codes, caches=None, start=0):   # (B, K, T) -> logits (B, T, K, V) for frame t+1
        B, _, T = codes.shape
        x = sum(e(codes[:, k]) for k, e in enumerate(self.emb)) + self.pos(torch.arange(start, start + T))
        for i, blk in enumerate(self.blocks):
            x = blk(x, None if caches is None else caches[i])
        return self.head(self.norm(x)).view(B, T, K, V)

    @torch.no_grad()
    def rollout(self, ctx, n, temp=1.0):          # ctx (B, K, L) -> (B, K, n) sampled frames
        was = self.training
        self.eval()
        ctx = ctx[:, :, -(self.max_t - n):]          # keep positions inside the table
        caches = [dict() for _ in self.blocks]
        logits = self(ctx, caches)[:, -1]
        out, pos = [], ctx.shape[2]
        for i in range(n):
            p = F.softmax(logits.float() / temp, -1)
            nxt = torch.multinomial(p.reshape(-1, V), 1).view(ctx.shape[0], K, 1)
            out.append(nxt)
            if i < n - 1:
                logits = self(nxt, caches, start=pos)[:, -1]
                pos += 1
        self.train(was)
        return torch.cat(out, 2)


# ---------------------------------------------------------------- data
class Codes:
    def __init__(self, files, rng):
        self.arrs = [np.load(f).astype(np.int64) for f in files]
        self.lens = np.array([a.shape[1] for a in self.arrs])
        self.rng = rng

    def batch(self, T, n):
        ok = np.nonzero(self.lens >= T)[0]
        idx = self.rng.choice(ok, n, p=self.lens[ok] / self.lens[ok].sum())
        out = []
        for i in idx:
            s = self.rng.integers(0, self.lens[i] - T + 1)
            out.append(self.arrs[i][:, s:s + T])
        return torch.from_numpy(np.stack(out))


def train_step(model, opt, sched, data, span_ms):
    H = math.ceil(span_ms / 1000 * FPS)
    L = max(1, round(lead_s(span_ms) * FPS))
    T = min(model.max_t, L + H)
    bs = BIG_BATCH if span_ms >= BIG_SPAN_MS else BATCH
    halves = []
    for dom in ("speech", "singing"):
        halves.append(data[dom].batch(T, bs // 2))
    x = torch.cat(halves)
    model.train()
    # (a) ordinary next-frame learning over the whole window
    logits = model(x[:, :, :-1])
    loss_tf = F.cross_entropy(logits.reshape(-1, V), x[:, :, 1:].permute(0, 2, 1).reshape(-1))
    # (b) rollout learning: predict the true span frames from the model's own guesses
    Lc = T - H
    guess = model.rollout(x[:, :, :Lc], H - 1) if H > 1 else x[:, :, Lc:Lc]
    inp = torch.cat([x[:, :, :Lc], guess], 2)
    lg = model(inp)[:, Lc - 1:]                                         # predicts frames Lc .. T-1
    loss_ro = F.cross_entropy(lg.reshape(-1, V), x[:, :, Lc:].permute(0, 2, 1).reshape(-1))
    loss = 0.5 * loss_tf + 0.5 * loss_ro
    opt.zero_grad()
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    opt.step()
    sched.step()
    return float(loss_tf.detach()), float(loss_ro.detach())


# ---------------------------------------------------------------- evaluation
class Codec:
    def __init__(self):
        from transformers import MusicgenForConditionalGeneration
        self.m = MusicgenForConditionalGeneration.from_pretrained("facebook/musicgen-small").audio_encoder.eval()
        self.sr = self.m.config.sampling_rate
        self.bw = min(self.m.config.target_bandwidths)
        self.hop = self.sr // FPS

    @torch.no_grad()
    def encode(self, x32):
        return self.m.encode(torch.from_numpy(x32)[None, None], bandwidth=self.bw).audio_codes[0, 0, :K]

    @torch.no_grad()
    def decode(self, codes):                       # (K, T) -> waveform at 32 kHz
        return self.m.decode(codes[None, None], [None]).audio_values[0, 0].numpy()


def eval_clip(model, codec, w32, cut32, span_ms, rng_seed):
    """Score one clip at one span. Returns {bin: {"model": mel, "hold": mel}} for the span's bin."""
    w16 = rs(w32, codec.sr, SR)
    cut = int(round(cut32 / codec.sr * SR))
    ctx16, truth = w16[:cut], w16[cut:]
    ntar = len(truth)
    lead = w32[max(0, cut32 - int(lead_s(span_ms) * codec.sr)):cut32]
    lead = lead[len(lead) % codec.hop:]                                 # whole frames, ending at the cut
    ctx_codes = codec.encode(lead.astype(np.float32))                   # heard audio only (no leak)
    H = math.ceil(span_ms / 1000 * FPS)
    torch.manual_seed(rng_seed)
    model.eval()
    fut = model.rollout(ctx_codes[None].repeat(N_FUT, 1, 1).long(), H)  # (N, K, H)
    keep = min(50, ctx_codes.shape[1])                                  # decode with real context in front
    tail32 = w32[cut32 - codec.sr // 10:cut32]
    mels = []
    for f in fut:
        y = codec.decode(torch.cat([ctx_codes[:, -keep:], f], 1))[keep * codec.hop:]
        y16 = rs(np.concatenate([tail32, y]), codec.sr, SR)[SR // 10:SR // 10 + ntar]
        y16 = np.pad(y16, (0, max(0, ntar - len(y16))))
        mels.append(frames_after_cut(np.concatenate([ctx16, y16]), cut)[0])
    mel_t, f0_t = frames_after_cut(np.concatenate([ctx16, truth]), cut)
    n = min(m.shape[1] for m in mels + [mel_t])
    mel_mean = np.mean([m[:, :n] for m in mels], 0)
    m_ctx, _ = frames_after_cut(ctx16, cut - int(0.1 * SR), ref=ctx16[-SR:])
    hold = np.repeat(m_ctx[:, -1:], n, 1)
    b = bin_for(span_ms)
    sm = score_one(truth, None, ctx16, mel_t[:, :n], f0_t[:n], mel_mean, None)[b].get("mel")
    sh = score_one(truth, None, ctx16, mel_t[:, :n], f0_t[:n], hold, None)[b].get("mel")
    return {"bin": b, "model": sm, "hold": sh}


def verdict(rows, by="performer"):
    """Clearly beats hold: >= MIN_N groups, bootstrap lower bound > 0, and >= 5% better."""
    from collections import defaultdict
    acc = defaultdict(list)
    for r in rows:
        if r["model"] is not None and r["hold"] is not None:
            acc[r[by]].append(r["hold"] - r["model"])
    rel = defaultdict(list)
    for r in rows:
        if r["hold"] is not None:
            rel[r[by]].append(r["hold"])
    d = np.array([np.mean(v) for v in acc.values()])
    if len(d) < MIN_N:
        return {"n": len(d), "clear": False}
    rng = np.random.default_rng(0)
    boots = d[rng.integers(0, len(d), (N_BOOT, len(d)))].mean(1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    base = np.mean([np.mean(v) for v in rel.values()])
    return {"n": len(d), "gain": float(d.mean()), "lo": float(lo), "hi": float(hi),
            "rel": float(d.mean() / base), "clear": bool(lo > 0 and d.mean() / base >= 0.05)}


def val_clips(val_list, span_ms, per_domain=30):
    per_domain = 2 if MAX_STEPS < 10 else per_domain
    """Fixed validation clips for a span: from held-out training-side files, cut 0.5 s after the
    lead-in, needing the span + 0.1 s after the cut."""
    need = lead_s(span_ms) + span_ms / 1000 + 0.6
    out = {"speech": [], "singing": []}
    for line in Path(val_list).read_text().splitlines():
        dom, perf, path, dur = line.split("\t")
        if float(dur) >= need and len(out[dom]) < per_domain:
            out[dom].append((perf, path))
    return out


def evaluate(model, codec, clips, span_ms, sr32, seed=0):
    rows = []
    for dom, lst in clips.items():
        for j, (perf, path) in enumerate(lst):
            x = load_mono(path, sr32)
            cut32 = int(round((lead_s(span_ms) + 0.5) * sr32))
            w = x[:cut32 + int(round((span_ms / 1000 + 0.1) * sr32)) + sr32 // 10]
            r = eval_clip(model, codec, w, cut32, span_ms, seed + j)
            rows.append({"domain": dom, "performer": perf, **r})
    return rows


def test_clips(items_path):
    items = [i for i in load_items(items_path) if not i.excluded]
    seen, picks = set(), []
    for i in items:
        if i.performer not in seen:
            seen.add(i.performer)
            picks.append(i)
    return picks


def evaluate_test(model, codec, items_path, span_ms):
    rows = []
    for j, it in enumerate(test_clips(items_path)):
        src = Path(it.source) if Path(it.source).is_absolute() else HERE.parent / "listen_test" / it.source
        w = cut_s(load_mono(src, codec.sr), codec.sr, it.start_s, NEED_S)
        cut32 = int(round((EARLY_S + LAST_S) * codec.sr))
        r = eval_clip(model, codec, w, cut32, span_ms, 1000 + j)
        rows.append({"domain": it.domain, "performer": it.performer, "item_id": it.item_id, **r})
    return rows


# ---------------------------------------------------------------- main
def main(a):
    torch.manual_seed(0)
    torch.set_num_threads(a.threads)
    rng = np.random.default_rng(0)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    split = json.loads(Path(a.split).read_text())          # {"speech": [...npy], "singing": [...npy]}
    data = {d: Codes(split[d], rng) for d in ("speech", "singing")}
    model = FrameLM()
    nparam = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, (s + 1) / WARMUP))
    codec = Codec()
    log = open(out / "train_log.jsonl", "a")
    print(f"model {nparam/1e6:.1f}M parameters; speech files {len(split['speech'])}, singing {len(split['singing'])}", flush=True)
    cleared, step, t_start = [], 0, time.time()
    for span in SPANS_MS:
        if time.time() - t_start > WALL_CAP_S:
            print("wall-clock cap reached: curriculum ends", flush=True)
            break
        clips = val_clips(a.val_list, span)
        passed, t0 = False, time.time()
        for s in range(MAX_STEPS):
            ltf, lro = train_step(model, opt, sched, data, span)
            step += 1
            if (s + 1) % 50 == 0:
                print(f"span {span} ms step {s+1}: next-frame {ltf:.3f} rollout {lro:.3f} ({time.time()-t0:.0f}s)", flush=True)
            if (s + 1) % CHUNK == 0 or time.time() - t_start > WALL_CAP_S:
                rows = evaluate(model, codec, clips, span, codec.sr)
                # validation groups are clips (few held-out speakers); the test uses performers
                v = {d: verdict([dict(r, clip=k) for k, r in enumerate(rows) if r["domain"] == d], by="clip")
                     for d in ("speech", "singing")}
                rec = {"span_ms": span, "step": s + 1, "total_step": step, "loss_tf": ltf, "loss_ro": lro,
                       "val": v, "val_means": {d: {"model": float(np.nanmean([r["model"] for r in rows if r["domain"] == d] or [np.nan])),
                                                   "hold": float(np.nanmean([r["hold"] for r in rows if r["domain"] == d] or [np.nan]))}
                                               for d in ("speech", "singing")}}
                log.write(json.dumps(rec) + "\n")
                log.flush()
                print("VAL", json.dumps(rec), flush=True)
                torch.save(model.state_dict(), out / "model.pt")
                if any(v[d]["clear"] for d in v):
                    passed = True
                    break
                if time.time() - t_start > WALL_CAP_S:
                    break
        cleared.append({"span_ms": span, "passed_on_val": passed, "steps": s + 1})
        (out / "curriculum.json").write_text(json.dumps(cleared, indent=1))
        if not passed:
            print(f"span {span} ms not cleared on validation within {MAX_STEPS} steps: curriculum ends", flush=True)
            break
    # one test pass, every span, final model
    test = {}
    for span in SPANS_MS:
        rows = evaluate_test(model, codec, a.items, span)
        test[span] = {"rows": rows, **{d: verdict([r for r in rows if r["domain"] == d]) for d in ("speech", "singing")}}
        print("TEST", span, {d: test[span][d] for d in ("speech", "singing")}, flush=True)
        (out / "test.json").write_text(json.dumps(test, indent=1, default=float))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True, help="json with training code files per domain")
    ap.add_argument("--val-list", required=True, help="tsv: domain, performer, wav path, seconds")
    ap.add_argument("--items", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--smoke", action="store_true", help="plumbing check: 2 spans, few steps, 2 clips")
    a = ap.parse_args()
    if a.smoke:
        SPANS_MS, MAX_STEPS, CHUNK = (50, 100), 4, 2
        _tc = test_clips
        test_clips = lambda p: _tc(p)[:2]
    main(a)

"""Scorers: how many bits each model needs to predict the hidden 2 s target.

Every scorer follows the same rule (../LOG.md, "identical units"):
  * the last 1 s is encoded ON ITS OWN, so its units cannot depend on the
    hidden target (no future leakage, ChatGPT review point 1);
  * the target's units come from encoding last 1 s + target together, once,
    and keeping only the target part (the target may "see" its own past);
  * the earlier 9 s variant (if any) is encoded on its own and put in front;
  * only the target's units are scored.
So the units being predicted are byte-identical in all four conditions; only
what comes before them changes.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import torch

LN2 = math.log(2.0)


@dataclass
class Score:
    bits: float                      # total bits to predict the target units
    n_units: int                     # how many target units were scored
    bins: dict = field(default_factory=dict)   # bits by time bin, e.g. "0.0-0.5s"
    ngram: dict = field(default_factory=dict)  # simple baselines on the same units


TIME_BINS = ((0.0, 0.5), (0.5, 1.0), (1.0, 2.0))


def ngram_bits(context: np.ndarray, target: np.ndarray, vocab: int) -> dict:
    """Unigram and bigram fitted only on this clip's own context (add-0.5).

    `context` and `target` are 1-D unit streams. These are the 'copy what you
    just heard' baselines: no training data, no model.
    """
    uni = np.full(vocab, 0.5)
    np.add.at(uni, context, 1)
    p_uni = uni / uni.sum()
    out = {"unigram": float(-np.log2(p_uni[target]).sum())}
    big: dict[int, np.ndarray] = {}
    for a, b in zip(context[:-1], context[1:]):
        big.setdefault(int(a), np.zeros(vocab))[b] += 1
    prev = int(context[-1]) if len(context) else None
    bits = 0.0
    for t in target:
        row = big.get(prev)
        if row is None:
            p = p_uni[t]
        else:  # interpolate with unigram so unseen pairs never get zero
            p = 0.5 * (row[t] + 0.5) / (row.sum() + 0.5 * vocab) + 0.5 * p_uni[t]
        bits -= math.log2(p)
        prev = int(t)
    out["bigram"] = float(bits)
    return out


# ---------------------------------------------------------------------------
# MusicGen-small (Meta, CC-BY-NC 4.0 weights). 32 kHz EnCodec, 4 codebooks, 50 frames/s.
# ---------------------------------------------------------------------------
class MusicGenScorer:
    name = "musicgen-small"

    def __init__(self, model_id: str = "facebook/musicgen-small", model=None, processor=None, device="cpu"):
        from transformers import AutoProcessor, MusicgenForConditionalGeneration
        self.model = model or MusicgenForConditionalGeneration.from_pretrained(model_id)
        self.model.eval().to(device)
        self.processor = processor or AutoProcessor.from_pretrained(model_id)
        self.device = device
        self.sr = self.model.config.audio_encoder.sampling_rate
        self.K = self.model.decoder.config.num_codebooks
        self.pad = self.model.decoder.config.pad_token_id
        self.bos = self.model.generation_config.decoder_start_token_id
        self.vocab = self.model.decoder.config.vocab_size
        hop = int(np.prod(self.model.config.audio_encoder.upsampling_ratios))
        self.fps = self.sr / hop
        # Pre-registered: empty text prompt, so no words steer the model.
        tok = self.processor.tokenizer([""], return_tensors="pt")
        self.text_ids = tok.input_ids.to(device)
        self.text_mask = tok.attention_mask.to(device)

    @torch.no_grad()
    def encode(self, wav: np.ndarray) -> np.ndarray:
        x = torch.from_numpy(wav).float()[None, None].to(self.device)
        bw = min(self.model.config.audio_encoder.target_bandwidths)
        codes = self.model.audio_encoder.encode(x, bandwidth=bw).audio_codes  # (chunks=1, B, K, T)
        assert codes.shape[2] >= self.K, f"codec gave {codes.shape[2]} codebooks, decoder wants {self.K}"
        return codes[0, 0, :self.K].cpu().numpy()  # (K, T)

    def prepare_final(self, final: np.ndarray, last_samples: int) -> dict:
        last_frames = int(round(last_samples / self.sr * self.fps))
        return {"last": self.encode(final[:last_samples]),            # context: never sees the target
                "target": self.encode(final)[:, last_frames:]}       # what gets scored

    @torch.no_grad()
    def score(self, early: np.ndarray | None, prep: dict) -> Score:
        ctx = self.encode(early) if early is not None else np.zeros((self.K, 0), dtype=prep["last"].dtype)
        ctx = np.concatenate([ctx, prep["last"]], axis=1)
        C = np.concatenate([ctx, prep["target"]], axis=1)  # (K, T)
        K, T = C.shape
        t0 = ctx.shape[1]                              # first target frame
        # delay pattern: codebook k is shifted right by k steps
        D = np.full((K, T + K - 1), self.pad, dtype=np.int64)
        for k in range(K):
            D[k, k:k + T] = C[k]
        dec_in = np.concatenate([np.full((K, 1), self.bos, dtype=np.int64), D[:, :-1]], axis=1)
        out = self.model(input_ids=self.text_ids, attention_mask=self.text_mask,
                         decoder_input_ids=torch.from_numpy(dec_in).to(self.device))
        logp = torch.log_softmax(out.logits.float(), dim=-1).cpu().numpy()  # (K, S, V)
        bits_tf = np.zeros(T - t0)                     # bits per target frame (summed over codebooks)
        for k in range(K):
            pos = np.arange(t0, T) + k
            bits_tf += -logp[k, pos, D[k, pos]] / LN2
        bins = {}
        for a, b in TIME_BINS:
            fa, fb = int(round(a * self.fps)), int(round(b * self.fps))
            bins[f"{a}-{b}s"] = float(bits_tf[fa:fb].sum())
        ng = {}
        for k in range(K):  # same baselines, codebook by codebook, summed
            r = ngram_bits(C[k, :t0], C[k, t0:], self.vocab)
            for key, v in r.items():
                ng[key] = ng.get(key, 0.0) + v
        return Score(bits=float(bits_tf.sum()), n_units=int((T - t0) * K), bins=bins, ngram=ng)

    @torch.no_grad()
    def continue_audio(self, context: np.ndarray, seconds: float, seed: int = 0) -> np.ndarray:
        torch.manual_seed(seed)
        inp = self.processor(audio=context, sampling_rate=self.sr, text=[""], return_tensors="pt").to(self.device)
        n_ctx = int(round(len(context) / self.sr * self.fps))
        audio = self.model.generate(**inp, do_sample=True, guidance_scale=3.0,
                                    max_new_tokens=n_ctx + int(seconds * self.fps) + self.K)
        return audio[0, 0].cpu().numpy()


# ---------------------------------------------------------------------------
# Speech-native unit language model (GSLM-style): HuBERT features -> k-means
# units -> causal transformer over units. Config is filled per checkpoint.
# ---------------------------------------------------------------------------
@dataclass
class UnitLMConfig:
    name: str
    hubert_id: str            # HF id of the HuBERT model that makes features
    layer: int                # which hidden layer feeds k-means
    km_centroids: str         # path to a (n_units, dim) .npy of k-means centroids
    lm_id: str                # HF id of the causal LM over units
    unit_offset: int = 0      # LM token id = unit + unit_offset
    bos_id: int | None = None
    dedup: bool = True        # collapse runs of the same unit (GSLM / TWIST / SLAM style)
    sr: int = 16000
    fps: float = 50.0         # HuBERT frame rate before dedup (25 for mhubert-25hz)
    normalize: bool = True    # zero-mean/unit-var the waveform first (False for fairseq-style HuBERTs)
    edge_pad: int = 0         # zero samples added at each end before HuBERT (slamkit uses 40)
    n_specials: int = 0       # LM tokens below unit_offset (pad, bos); masked out when scoring
    lm_loader: str = ""       # "" = AutoModelForCausalLM; "slamkit" = slamkit UnitLM safetensors


class UnitLMScorer:
    def __init__(self, cfg: UnitLMConfig, hubert=None, centroids=None, lm=None, device="cpu"):
        from transformers import AutoModelForCausalLM, HubertModel
        self.cfg = cfg
        self.sr = cfg.sr
        self.name = cfg.name
        self.device = device
        self.hubert = (hubert or HubertModel.from_pretrained(cfg.hubert_id)).eval().to(device)
        self.C = torch.from_numpy(centroids if centroids is not None else np.load(cfg.km_centroids)).float().to(device)
        if lm is None:
            if cfg.lm_loader == "slamkit":
                from unitlm_configs import load_slamkit_lm
                lm = load_slamkit_lm(cfg.lm_id)
            else:
                lm = AutoModelForCausalLM.from_pretrained(cfg.lm_id)
        self.lm = lm.eval().to(device)
        self.n_units = self.C.shape[0]

    @torch.no_grad()
    def units(self, wav: np.ndarray) -> np.ndarray:
        """Frame-level units (no dedup yet)."""
        x = torch.from_numpy(wav).float()[None].to(self.device)
        if self.cfg.normalize:
            x = (x - x.mean()) / (x.std() + 1e-7)
        if self.cfg.edge_pad:
            x = torch.nn.functional.pad(x, (self.cfg.edge_pad, self.cfg.edge_pad))
        h = self.hubert(x, output_hidden_states=True).hidden_states[self.cfg.layer][0]  # (T, D)
        d = torch.cdist(h, self.C)
        return d.argmin(dim=1).cpu().numpy()

    @staticmethod
    def _dedup(u: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if len(u) == 0:
            return u, np.zeros(0, dtype=int)
        keep = np.r_[True, u[1:] != u[:-1]]
        return u[keep], np.nonzero(keep)[0]

    def prepare_final(self, final: np.ndarray, last_samples: int) -> dict:
        cut_frame = int(round(last_samples / self.sr * self.cfg.fps))
        return {"last": self.units(final[:last_samples]),            # context: never sees the target
                "target": self.units(final)[cut_frame:]}             # what gets scored

    @torch.no_grad()
    def score(self, early: np.ndarray | None, prep: dict) -> Score:
        last_u, tgt_u = prep["last"], prep["target"]
        eu = self.units(early) if early is not None else np.zeros(0, dtype=last_u.dtype)
        frame_idx = np.arange(len(tgt_u))
        if self.cfg.dedup:   # dedup each block on its own so the target stream is identical everywhere
            eu, _ = self._dedup(eu)
            last_u, _ = self._dedup(last_u)
            tgt_u, frame_idx = self._dedup(tgt_u)
        seq = np.concatenate([eu, last_u, tgt_u]).astype(np.int64) + self.cfg.unit_offset
        t0 = len(eu) + len(last_u)
        if self.cfg.bos_id is not None:
            seq = np.r_[self.cfg.bos_id, seq]
            t0 += 1
        logits = self.lm(torch.from_numpy(seq)[None].to(self.device)).logits[0].float()
        if self.cfg.n_specials:   # only real units can come next: renormalise over them
            logits[:, :self.cfg.n_specials] = float("-inf")
        logp = torch.log_softmax(logits, -1).cpu().numpy()
        pos = np.arange(t0, len(seq))
        bits_u = -logp[pos - 1, seq[pos]] / LN2
        bins = {}
        for a, b in TIME_BINS:
            m = (frame_idx >= a * self.cfg.fps) & (frame_idx < b * self.cfg.fps)
            bins[f"{a}-{b}s"] = float(bits_u[m].sum())
        ctx = np.concatenate([eu, last_u]).astype(np.int64)
        ng = ngram_bits(ctx, tgt_u.astype(np.int64), self.n_units)
        return Score(bits=float(bits_u.sum()), n_units=len(tgt_u), bins=bins, ngram=ng)


def leak_check(scorer, final: np.ndarray, last_samples: int, seed: int = 0) -> dict:
    """ChatGPT review point 1: does the hidden target change any context unit?

    Replace the hidden 2 s with silence, then with unrelated noise, and compare
    the context units the predictor is given. They must be value-identical.
    Also reports what the OLD method (encode last 1 s + target together, keep
    the first second) would have done, to show the leak this fixes.
    """
    rng = np.random.default_rng(seed)
    variants = {"real": final.copy(), "silence": final.copy(), "noise": final.copy()}
    variants["silence"][last_samples:] = 0
    variants["noise"][last_samples:] = (rng.standard_normal(len(final) - last_samples) * 0.1).astype(np.float32)
    enc = scorer.encode if hasattr(scorer, "encode") else scorer.units
    new = {k: scorer.prepare_final(v, last_samples)["last"] for k, v in variants.items()}
    n_last = new["real"].shape[-1]
    old = {k: enc(v)[..., :n_last] for k, v in variants.items()}
    def per_cb(d):  # changed context units per codebook (rows), for each replacement
        a = np.atleast_2d(d["real"])
        return {k: np.atleast_2d(d[k] != d["real"]).sum(axis=1).tolist() for k in ("silence", "noise")} | {"of": a.shape[1]}
    return {
        "new_changed_per_codebook": per_cb(new),
        "old_changed_per_codebook": per_cb(old),
        "new_identical": all(np.array_equal(new["real"], new[k]) for k in ("silence", "noise")),
        "old_identical": all(np.array_equal(old["real"], old[k]) for k in ("silence", "noise")),
        "old_units_changed_frac": float(np.mean([np.mean(old["real"] != old[k]) for k in ("silence", "noise")])),
    }

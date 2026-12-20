"""Checkpoints for the speech-native unit language model (models.UnitLMScorer).

Chosen 20 Dec 2026: SLAM-scaled (slprl/slam_scaled, MIT licence), the strongest
openly downloadable GSLM-family unit LM that loads in plain transformers.
  * units: mhubert-base-25hz (TWIST tokenizer), layer 11, 500 k-means units,
    deduplicated, 25 frames per second;
  * LM: Qwen2.5-0.5B fine-tuned on those units (LibriSpeech train,
    Libri-Light, synthetic sTinyStories), then DPO on SpokenSwag;
  * token ids: 0 = pad, 1 = bos/eos, unit u = u + 2 (slamkit UnitTokeniser).
The k-means centroids come from Meta's TWIST release; convert them once with
  python unitlm_configs.py --kmeans mhubert_base_25hz_cp_mls_cv_sp_fisher_L11_km500.bin --out km500.npy
"""
from __future__ import annotations

import os

from models import UnitLMConfig

KMEANS_URL = ("https://dl.fbaipublicfiles.com/textless_nlp/twist/speech_tokenizer/"
              "mhubert_base_25hz_cp_mls_cv_sp_fisher_L11_km500.bin")

CONFIGS = {
    "slam": UnitLMConfig(
        name="slam-scaled",
        hubert_id="slprl/mhubert-base-25hz",
        layer=11,
        km_centroids=os.environ.get("SLAM_KM", "work/mhubert25_L11_km500.npy"),
        lm_id="slprl/slam_scaled",
        unit_offset=2,
        bos_id=1,
        dedup=True,
        sr=16000,
        fps=25.0,
        normalize=False,   # slamkit feeds raw waveform to HuBERT
        edge_pad=40,       # slamkit pads 40 samples each side
        n_specials=2,
        lm_loader="slamkit",
    ),
}


def load_slamkit_lm(repo_id: str):
    """Load a slamkit UnitLM checkpoint as a plain transformers causal LM.

    The checkpoint wraps a base LM under the key prefix "lm."; its config
    holds the base model's config under "base_config"."""
    import json

    from huggingface_hub import hf_hub_download
    from safetensors.torch import load_file
    from transformers import AutoConfig, AutoModelForCausalLM

    cfg = json.load(open(hf_hub_download(repo_id, "config.json")))
    base = dict(cfg["base_config"])
    base_cfg = AutoConfig.for_model(base.pop("model_type"), **{k: v for k, v in base.items()
                                                                if k not in ("torch_dtype", "_name_or_path")})
    base_cfg.vocab_size = cfg["vocab_size"]
    model = AutoModelForCausalLM.from_config(base_cfg)
    sd = load_file(hf_hub_download(repo_id, "model.safetensors"))
    sd = {k[3:]: v for k, v in sd.items() if k.startswith("lm.")}
    missing, unexpected = model.load_state_dict(sd, strict=False)
    missing = [m for m in missing if not (m == "lm_head.weight" and base_cfg.tie_word_embeddings)]
    if missing or unexpected:
        raise RuntimeError(f"slamkit checkpoint mismatch: missing {missing[:5]}, unexpected {unexpected[:5]}")
    if base_cfg.tie_word_embeddings:
        model.tie_weights()
    return model.float()


if __name__ == "__main__":
    import argparse
    import warnings

    import joblib
    import numpy as np

    ap = argparse.ArgumentParser()
    ap.add_argument("--kmeans", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        km = joblib.load(a.kmeans)
    np.save(a.out, km.cluster_centers_.astype(np.float32))
    print(a.out, km.cluster_centers_.shape)

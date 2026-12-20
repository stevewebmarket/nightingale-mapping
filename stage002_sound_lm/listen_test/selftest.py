"""End-to-end check of the whole pipeline with tiny RANDOM models and made-up audio.

No downloads. It proves the plumbing (conditions, identical target units,
scoring, statistics) runs; the numbers it prints mean nothing.

  python selftest.py
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import soundfile as sf
import torch

import analyse
import build_items
import score
from common import CONDITIONS, build_conditions, load_items


def synth(path: Path, seed: int, secs=14.0, sr=16000):
    rng = np.random.default_rng(seed)
    t = np.arange(int(secs * sr)) / sr
    notes = rng.choice([220, 247, 262, 294, 330, 349, 392], size=int(secs * 4))
    f = notes[(t * 4).astype(int)]
    x = 0.3 * np.sin(2 * np.pi * np.cumsum(f) / sr) + 0.02 * rng.standard_normal(len(t))
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), x.astype(np.float32), sr)


def fake_data(root: Path):
    k = 0
    for spk in ("11", "22", "33"):
        for chap in ("100", "200"):
            for utt in ("0001", "0002"):
                synth(root / "ls" / spk / chap / f"{spk}-{chap}-{utt}.flac", k); k += 1
    for singer in ("f1", "m1", "m2"):
        for song in ("caro", "dona", "row"):
            synth(root / "vs" / singer / "excerpts" / "straight" / f"{singer}_{song}_straight.wav", k); k += 1
    # one clip that repeats itself, to check the repeat filter
    a = sf.read(str(root / "vs" / "f1" / "excerpts" / "straight" / "f1_caro_straight.wav"))[0]
    sr = 16000
    a[int(10.5 * sr):int(12.5 * sr)] = a[int(2 * sr):int(4 * sr)]
    sf.write(str(root / "vs" / "f1" / "excerpts" / "straight" / "f1_caro_straight.wav"), a, sr)


def tiny_musicgen():
    from transformers import (EncodecConfig, MusicgenConfig, MusicgenDecoderConfig,
                              MusicgenForConditionalGeneration, T5Config)
    cfg = MusicgenConfig(
        text_encoder=T5Config(d_model=16, d_ff=32, num_layers=1, num_heads=2, vocab_size=32, d_kv=8),
        audio_encoder=EncodecConfig(sampling_rate=32000, upsampling_ratios=[8, 5, 4, 4], codebook_size=64,
                      hidden_size=16, num_filters=4, num_lstm_layers=1, target_bandwidths=[2.2],
                      codebook_dim=16, audio_channels=1, chunk_length_s=None, overlap=None),
        decoder=MusicgenDecoderConfig(vocab_size=64, num_codebooks=4, hidden_size=32, num_hidden_layers=2,
                              num_attention_heads=2, ffn_dim=64, pad_token_id=64, bos_token_id=64,
                              max_position_embeddings=2048))
    m = MusicgenForConditionalGeneration(cfg)
    m.generation_config.decoder_start_token_id = 64
    m.generation_config.pad_token_id = 64
    tok = lambda texts, return_tensors=None: SimpleNamespace(
        input_ids=torch.ones(len(texts), 1, dtype=torch.long), attention_mask=torch.ones(len(texts), 1, dtype=torch.long))
    from models import MusicGenScorer
    return MusicGenScorer(model=m, processor=SimpleNamespace(tokenizer=tok))


def tiny_unitlm():
    from transformers import GPT2Config, GPT2LMHeadModel, HubertConfig, HubertModel
    from models import UnitLMConfig, UnitLMScorer
    hub = HubertModel(HubertConfig(hidden_size=32, num_hidden_layers=2, num_attention_heads=2,
                                   intermediate_size=64, conv_dim=(32,) * 7, num_conv_pos_embeddings=16,
                                   num_conv_pos_embedding_groups=4))
    lm = GPT2LMHeadModel(GPT2Config(vocab_size=21, n_embd=32, n_layer=2, n_head=2, n_positions=2048))
    cfg = UnitLMConfig(name="tiny-unitlm", hubert_id="-", layer=2, km_centroids="-", lm_id="-",
                       unit_offset=0, bos_id=20, dedup=True)
    return UnitLMScorer(cfg, hubert=hub, centroids=np.random.default_rng(0).standard_normal((20, 32)), lm=lm)


def main():
    torch.manual_seed(0)
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        fake_data(d)
        recs = list(build_items.scan_librispeech(d / "ls")) + list(build_items.scan_vocalset(d / "vs"))
        items = build_items.build(recs)
        build_items.save_items(items, d / "items.jsonl")
        rep = [i for i in items if i.item_id.endswith("f1_caro_straight")][0]
        print("repeat filter on planted repeat:", rep.repeat_score, rep.exclude_reason)
        assert rep.excluded and rep.exclude_reason == "target repeats earlier audio"
        others = [i.repeat_score for i in items if i is not rep]
        print("max repeat score elsewhere:", max(others))

        for scorer in (tiny_musicgen(), tiny_unitlm()):
            it = [i for i in load_items(d / "items.jsonl") if not i.excluded][0]
            c = build_conditions(it, scorer.sr)
            lens = {k: (None if v is None else len(v)) for k, v in c["early"].items()}
            assert len(set(v for v in lens.values() if v)) == 1, lens
            from models import leak_check
            lc = leak_check(scorer, c["final"], c["last_samples"])
            print(scorer.name, "leak check:", lc)
            assert lc["new_identical"], "context units depend on hidden audio"
            out = d / f"scores_{scorer.name}.jsonl"
            score.run(d / "items.jsonl", out, scorer)
            rows = [__import__("json").loads(l) for l in out.read_text().splitlines()]
            n = {cond: rows[0]["conditions"][cond]["n_units"] for cond in CONDITIONS}
            assert len(set(n.values())) == 1, f"target unit count differs: {n}"
            print(scorer.name, "target units per condition:", n)
        import sys
        sys.argv = ["analyse.py", str(d / "scores_musicgen-small.jsonl"), str(d / "scores_tiny-unitlm.jsonl"),
                    "--out", str(d / "results"), "--items", str(d / "items.jsonl")]
        exec(compile(Path(analyse.__file__).read_text(), "analyse.py", "exec"), {"__name__": "__main__"})
        print("SELFTEST OK (random models: ignore the numbers)")


if __name__ == "__main__":
    main()

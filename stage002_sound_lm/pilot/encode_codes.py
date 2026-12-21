"""Turn training voices into MusicGen's codec tokens (EnCodec 32 kHz, 4 codebooks, 50 frames/s).

  python encode_codes.py --list files.txt --out codes/ [--threads 4]

One .npy per file, shape (4, frames), int16. Resumable (skips files already encoded).
These tokens keep pitch to within about 4-9 cents (listen_test/pitch_check.py).
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "listen_test"))
from common import load_mono  # noqa: E402


def out_name(path: str) -> str:
    return Path(path).stem + "-" + hashlib.sha1(path.encode()).hexdigest()[:8] + ".npy"


def main(list_path, out, threads):
    from transformers import MusicgenForConditionalGeneration
    torch.set_num_threads(threads)
    codec = MusicgenForConditionalGeneration.from_pretrained("facebook/musicgen-small").audio_encoder.eval()
    sr = codec.config.sampling_rate
    bw = min(codec.config.target_bandwidths)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    files = [l.strip() for l in Path(list_path).read_text().splitlines() if l.strip()]
    for n, f in enumerate(files):
        dst = out / out_name(f)
        if dst.exists():
            continue
        x = load_mono(f, sr)
        with torch.no_grad():
            codes = codec.encode(torch.from_numpy(x)[None, None], bandwidth=bw).audio_codes[0, 0, :4]
        np.save(dst, codes.numpy().astype(np.int16))
        if n % 100 == 0:
            print(f"[{n+1}/{len(files)}] {f}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    main(a.list, a.out, a.threads)

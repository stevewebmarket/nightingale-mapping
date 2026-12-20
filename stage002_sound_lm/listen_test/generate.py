"""Let MusicGen-small carry on by itself, so we can listen (conditions 1 and 2).

  python generate.py --items work/items.jsonl --per-domain 3 --seconds 10 --out results/listen

Writes, per clip: <id>_heard_c1.wav / _heard_c2.wav (what it heard), <id>_real.wav (what really
came next), and <id>_cont_c1.wav / _cont_c2.wav (its own continuation, 10 s; listen at 1, 5, 10 s).
The speech unit model needs a unit-to-audio vocoder for this; not wired in yet (see LOG.md).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import soundfile as sf

from common import build_conditions, load_items
from models import MusicGenScorer

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", required=True)
    ap.add_argument("--per-domain", type=int, default=3)
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--out", default="results/listen")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    m = MusicGenScorer()
    items = [i for i in load_items(a.items) if not i.excluded]
    for dom in ("speech", "singing"):
        seen = set()
        picks = []
        for i in items:  # one clip per performer, first ones in order
            if i.domain == dom and i.performer not in seen:
                picks.append(i); seen.add(i.performer)
        for it in picks[:a.per_domain]:
            c = build_conditions(it, m.sr)
            last = c["final"][:c["last_samples"]]
            sf.write(out / f"{it.item_id}_real.wav", c["final"], m.sr)
            for cond, early in (("c1", None), ("c2", c["early"]["c2_last10s"])):
                heard = last if early is None else np.concatenate([early, last])
                sf.write(out / f"{it.item_id}_heard_{cond}.wav", heard, m.sr)
                cont = m.continue_audio(heard, a.seconds)
                sf.write(out / f"{it.item_id}_cont_{cond}.wav", cont[len(heard):], m.sr)
                print("wrote", it.item_id, cond, flush=True)

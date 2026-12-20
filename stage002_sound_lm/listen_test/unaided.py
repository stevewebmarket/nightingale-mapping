"""Unaided continuation score (review 1, scoring point): no hidden audio is ever fed back.

The 2 s scoring test hands the model each true target unit as it goes, so it
cannot say how well the model carries on by itself. Here the model hears the
lead-in (condition 1 or 2), then generates N futures on its own. We compare
them with what really happened, at 0-1 s and 4-5 s after the cut, using the
ENERGY SCORE on simple sound features. The energy score rewards a spread of
futures that contains the real one, so a model is not punished for picking one
of several plausible futures (Claude's answer to "several plausible futures").

  ES = mean_i |X_i - y| - 0.5 * mean_ij |X_i - X_j|     (lower is better)

Features per window: mean log-mel (64 bands), z-scored by the clip's own
lead-in. Baseline with no model: repeat the last heard second.

  python unaided.py --items work/items.jsonl --n 4 --out work/unaided_musicgen.jsonl
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from common import EARLY_S, LAST_S, cut, load_mono, log_mel, make_early, load_items

HORIZON_S = 5.0
WINDOWS = ((0.0, 1.0), (4.0, 5.0))


def feats(x, sr, ref_mu, ref_sd):
    m = log_mel(x, sr)
    return ((m.mean(axis=1) - ref_mu) / ref_sd)


def energy_score(samples: list[np.ndarray], y: np.ndarray) -> float:
    X = np.stack(samples)
    a = np.linalg.norm(X - y, axis=1).mean()
    b = np.linalg.norm(X[:, None] - X[None], axis=2).mean() if len(X) > 1 else 0.0
    return float(a - 0.5 * b)


def run(items_path, out_path, n, limit=None):
    from models import MusicGenScorer
    m = MusicGenScorer()
    sr = m.sr
    need = EARLY_S + LAST_S + HORIZON_S
    out = Path(out_path)
    done = {json.loads(l)["item_id"] for l in out.read_text().splitlines()} if out.exists() else set()
    items = [i for i in load_items(items_path) if not i.excluded]
    with out.open("a") as f:
        for it in items[:limit]:
            if it.item_id in done:
                continue
            x = load_mono(it.source, sr)
            w = cut(x, sr, it.start_s, need)
            if len(w) < int(need * sr):
                continue  # recording too short for a 5 s horizon
            e, l = int(EARLY_S * sr), int((EARLY_S + LAST_S) * sr)
            lead = w[:l]
            lm = log_mel(lead, sr)
            mu, sd = lm.mean(axis=1), lm.std(axis=1) + 1e-6
            rng = np.random.default_rng(0)
            heard = {"c1_last1s": w[e:l],
                     "c2_last10s": np.concatenate([make_early(w[:e], sr, "ordered", rng), w[e:l]])}
            row = {"item_id": it.item_id, "domain": it.domain, "performer": it.performer, "model": m.name, "es": {}}
            real = w[l:]
            for a, b in WINDOWS:
                key = f"{a:.0f}-{b:.0f}s"
                y = feats(cut(real, sr, a, b - a), sr, mu, sd)
                rep = feats(w[e:l], sr, mu, sd)  # baseline: the last heard second again
                row["es"].setdefault("repeat_last_second", {})[key] = float(np.linalg.norm(rep - y))
            for cond, h in heard.items():
                gens = [m.continue_audio(h, HORIZON_S, seed=s)[len(h):] for s in range(n)]
                for a, b in WINDOWS:
                    key = f"{a:.0f}-{b:.0f}s"
                    y = feats(cut(real, sr, a, b - a), sr, mu, sd)
                    xs = [feats(cut(g, sr, a, b - a), sr, mu, sd) for g in gens if len(g) >= int(b * sr)]
                    row["es"].setdefault(cond, {})[key] = energy_score(xs, y) if xs else None
            f.write(json.dumps(row) + "\n"); f.flush()
            print(it.item_id, json.dumps(row["es"]), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", required=True)
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    run(a.items, a.out, a.n, a.limit)

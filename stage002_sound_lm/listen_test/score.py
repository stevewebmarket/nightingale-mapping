"""Score every kept item under the four conditions with one model.

  python score.py --items work/items.jsonl --model musicgen --out work/scores_musicgen.jsonl
  python score.py --items work/items.jsonl --model unitlm --unitlm-config slam --out work/scores_unitlm.jsonl

Resumable: items already in --out are skipped.
"""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict
from pathlib import Path

import torch

from common import CONDITIONS, build_conditions, load_items
from models import leak_check

LEAK_CHECK_ITEMS = 10


def get_scorer(name: str, unitlm_config: str | None):
    if name == "musicgen":
        from models import MusicGenScorer
        return MusicGenScorer()
    if name == "unitlm":
        from models import UnitLMScorer
        from unitlm_configs import CONFIGS
        return UnitLMScorer(CONFIGS[unitlm_config])
    raise SystemExit(f"unknown model {name}")


def run(items_path, out_path, scorer, limit=None):
    items = [i for i in load_items(items_path) if not i.excluded][:limit]
    out = Path(out_path)
    done = set()
    if out.exists():
        done = {json.loads(l)["item_id"] for l in out.read_text().splitlines() if l.strip()}
    with out.open("a") as f:
        for n, it in enumerate(items):
            if it.item_id in done:
                continue
            t = time.time()
            c = build_conditions(it, scorer.sr)
            prep = scorer.prepare_final(c["final"], c["last_samples"])
            row = {"item_id": it.item_id, "domain": it.domain, "performer": it.performer,
                   "model": scorer.name, "conditions": {}}
            if n < LEAK_CHECK_ITEMS:   # review point 1: hidden audio must not change context units
                row["leak_check"] = leak_check(scorer, c["final"], c["last_samples"])
                assert row["leak_check"]["new_identical"], f"context units depend on hidden audio: {it.item_id}"
            for cond in CONDITIONS:
                s = scorer.score(c["early"][cond], prep)
                row["conditions"][cond] = asdict(s)
            f.write(json.dumps(row) + "\n")
            f.flush()
            print(f"[{n+1}/{len(items)}] {it.item_id} " +
                  " ".join(f"{k[:2]}={v['bits']:.0f}" for k, v in row["conditions"].items()) +
                  f"  ({time.time()-t:.1f}s)", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", required=True)
    ap.add_argument("--model", required=True, choices=["musicgen", "unitlm"])
    ap.add_argument("--unitlm-config")
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--threads", type=int, default=0)
    a = ap.parse_args()
    if a.threads:
        torch.set_num_threads(a.threads)
    run(a.items, a.out, get_scorer(a.model, a.unitlm_config), a.limit)

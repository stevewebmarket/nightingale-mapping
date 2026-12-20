"""Score every kept item under the four conditions with one model.

  python score.py --items work/items.jsonl --model musicgen --out work/scores_musicgen.jsonl
  python score.py --items work/items.jsonl --model unitlm --unitlm-config slam --out work/scores_unitlm.jsonl

Resumable: items already in --out are skipped.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import time
from dataclasses import asdict
from pathlib import Path

import torch

from common import CONDITIONS, build_conditions, load_items
from models import leak_check

LEAK_CHECK_ITEMS = 10   # per domain (speech and singing), ChatGPT review V01 response


def run_info(items_path, scorer) -> dict:
    """What produced these scores (ChatGPT review V01 response): code commit,
    model checkpoints and revisions, item list hash, scorer config. A resumed
    run must match exactly, or it stops."""
    here = Path(__file__).parent
    def git(*a):
        try:
            return subprocess.run(["git", *a], cwd=here, capture_output=True, text=True).stdout.strip()
        except OSError:
            return ""
    code = git("rev-parse", "HEAD")
    dirty = git("status", "--porcelain", "--untracked-files=no", "--", ".")
    revs = {}
    for name in ("model", "hubert", "lm"):
        m = getattr(scorer, name, None)
        cfg = getattr(m, "config", None)
        if cfg is not None:
            revs[name] = {"id": getattr(cfg, "_name_or_path", ""), "revision": getattr(cfg, "_commit_hash", None)}
    if hasattr(scorer, "cfg"):
        revs["unitlm_config"] = {k: str(v) for k, v in vars(scorer.cfg).items()}
        try:
            from huggingface_hub import model_info
            revs["lm"]["revision"] = revs["lm"].get("revision") or model_info(scorer.cfg.lm_id).sha
        except Exception:
            pass
        revs["km_centroids_sha256"] = hashlib.sha256(Path(scorer.cfg.km_centroids).read_bytes()).hexdigest()[:16]
    return {"code_commit": code, "code_dirty": bool(dirty), "model": scorer.name, "checkpoints": revs,
            "items_sha256": hashlib.sha256(Path(items_path).read_bytes()).hexdigest()[:16]}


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
    info = run_info(items_path, scorer)
    done = set()
    if out.exists():
        rows = [json.loads(l) for l in out.read_text().splitlines() if l.strip()]
        for r in rows:
            if r.get("run") != info:
                raise SystemExit(f"{out} was made by a different run (code, model, items or config); "
                                 f"start a new output file.\n  old: {r.get('run')}\n  new: {info}")
        done = {r["item_id"] for r in rows}
    leak_left = {"speech": LEAK_CHECK_ITEMS, "singing": LEAK_CHECK_ITEMS}
    with out.open("a") as f:
        for n, it in enumerate(items):
            if it.item_id in done:
                continue
            t = time.time()
            c = build_conditions(it, scorer.sr)
            prep = scorer.prepare_final(c["final"], c["last_samples"])
            row = {"item_id": it.item_id, "domain": it.domain, "performer": it.performer,
                   "model": scorer.name, "run": info, "conditions": {}}
            if leak_left.get(it.domain, 0) > 0:   # hidden audio must not change context units
                leak_left[it.domain] -= 1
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

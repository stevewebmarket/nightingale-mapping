"""Exploratory baseline added after the pilot test (not pre-registered): predict the average
spectrum of everything heard in the lead-in, held flat. Same clips, cut, bins and scoring as
train_pilot.py's test.

  python avg_baseline.py --items ../listen_test/work/items.jsonl --pilot-test test.json --out avg.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "listen_test"))
sys.path.insert(0, str(HERE))
from common import EARLY_S, LAST_S, NEED_S, cut as cut_s, load_mono  # noqa: E402
from horizon import SR, frames_after_cut, score_one  # noqa: E402
from train_pilot import SPANS_MS, bin_for, lead_s, test_clips, verdict  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--items", required=True)
ap.add_argument("--pilot-test", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
pilot = json.loads(Path(a.pilot_test).read_text())
out = {}
for span in SPANS_MS:
    rows = []
    prow = {r["item_id"]: r for r in pilot[str(span)]["rows"]}
    for it in test_clips(a.items):
        src = Path(it.source) if Path(it.source).is_absolute() else HERE.parent / "listen_test" / it.source
        w = cut_s(load_mono(src, SR), SR, it.start_s, NEED_S)
        cut = int(round((EARLY_S + LAST_S) * SR))
        ctx, truth = w[:cut], w[cut:]
        mel_t, f0_t = frames_after_cut(np.concatenate([ctx, truth]), cut)
        lead = ctx[-int(lead_s(span) * SR):]
        m_lead, _ = frames_after_cut(lead, 0, ref=ctx[-SR:])         # every full window of the lead-in
        avg = np.repeat(m_lead.mean(1, keepdims=True), mel_t.shape[1], 1)
        b = bin_for(span)
        s_avg = score_one(truth, None, ctx, mel_t, f0_t, avg, None)[b].get("mel")
        p = prow[it.item_id]
        rows.append({"domain": it.domain, "performer": it.performer, "item_id": it.item_id,
                     "model": p["model"], "hold": s_avg, "pilot_hold": p["hold"]})
    out[span] = {"rows": rows, **{d: verdict([r for r in rows if r["domain"] == d]) for d in ("speech", "singing")}}
    for d in ("speech", "singing"):
        rr = [r for r in rows if r["domain"] == d]
        print(span, d, bin_for(span), f"pilot {np.mean([r['model'] for r in rr]):.2f} "
              f"heard-average {np.mean([r['hold'] for r in rr]):.2f} hold-last {np.mean([r['pilot_hold'] for r in rr]):.2f}",
              "pilot clearly beats heard-average" if out[span][d]["clear"] else "", flush=True)
Path(a.out).write_text(json.dumps(out, indent=1, default=float))

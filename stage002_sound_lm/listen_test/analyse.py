"""Turn score files into the pre-registered verdict.

  python analyse.py work/scores_musicgen.jsonl [work/scores_unitlm.jsonl ...] --out results

For each model and each domain (speech, singing are never pooled):
  loss = bits per second of hidden target, averaged per performer first.
  gain(A over B) = 1 - loss_A / loss_B, with a 95% bootstrap interval
  from resampling performers (10,000 draws, seed 0).
Pre-registered verdict (../LOG.md):
  PASS     c2 beats the strongest simple baseline by >= 5% AND its lower bound > 0,
           AND c2 beats c3 (shuffled) and c4 (swapped) with lower bounds > 0.
  SHORTCUT c2 passes the first test but not both controls.
  FAIL     otherwise.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from common import CONDITIONS, TARGET_S

N_BOOT, SEED, BAR = 10_000, 0, 0.05


def per_performer(rows, key):
    """Mean bits/s per performer for a value picked by key(row)."""
    acc = defaultdict(list)
    for r in rows:
        acc[r["performer"]].append(key(r) / TARGET_S)
    perfs = sorted(acc)
    return perfs, np.array([np.mean(acc[p]) for p in perfs])


def gain_ci(a: np.ndarray, b: np.ndarray, rng) -> tuple[float, float, float]:
    g = 1 - a.mean() / b.mean()
    idx = rng.integers(0, len(a), size=(N_BOOT, len(a)))
    boots = 1 - a[idx].mean(1) / b[idx].mean(1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return float(g), float(lo), float(hi)


def analyse(rows):
    rng = np.random.default_rng(SEED)
    cond = {c: per_performer(rows, lambda r, c=c: r["conditions"][c]["bits"])[1] for c in CONDITIONS}
    perfs, _ = per_performer(rows, lambda r: 0.0)
    base = {
        "model, last 1 s only (c1)": cond["c1_last1s"],
        "unigram on 10 s context": per_performer(rows, lambda r: r["conditions"]["c2_last10s"]["ngram"]["unigram"])[1],
        "bigram on 10 s context": per_performer(rows, lambda r: r["conditions"]["c2_last10s"]["ngram"]["bigram"])[1],
    }
    strongest = min(base, key=lambda k: base[k].mean())
    out = {"n_performers": len(perfs), "n_items": len(rows),
           "bits_per_s": {c: float(v.mean()) for c, v in cond.items()},
           "baselines_bits_per_s": {k: float(v.mean()) for k, v in base.items()},
           "strongest_baseline": strongest}
    c2 = cond["c2_last10s"]
    out["gain_vs_strongest"] = gain_ci(c2, base[strongest], rng)
    out["gain_vs_c1"] = gain_ci(c2, cond["c1_last1s"], rng)
    out["gain_vs_c3_shuffled"] = gain_ci(c2, cond["c3_shuffled"], rng)
    out["gain_vs_c4_swapped"] = gain_ci(c2, cond["c4_swapped"], rng)
    out["gain_vs_c5_rotated"] = gain_ci(c2, cond["c5_rotated"], rng)   # diagnostic, not in verdict
    bins = list(rows[0]["conditions"]["c1_last1s"]["bins"])
    out["gain_vs_c1_by_bin"] = {}
    for b in bins:
        a = per_performer(rows, lambda r, b=b: r["conditions"]["c2_last10s"]["bins"][b])[1]
        z = per_performer(rows, lambda r, b=b: r["conditions"]["c1_last1s"]["bins"][b])[1]
        out["gain_vs_c1_by_bin"][b] = gain_ci(a, z, rng)
    g, lo, _ = out["gain_vs_strongest"]
    first = g >= BAR and lo > 0
    controls = out["gain_vs_c3_shuffled"][1] > 0 and out["gain_vs_c4_swapped"][1] > 0
    out["verdict"] = "PASS" if first and controls else ("SHORTCUT" if first else "FAIL")
    return out


def clips_md(items_path):
    """Exclusions, performer counts and swap key/tempo match, per domain (review 1)."""
    from collections import Counter
    from common import load_items
    items = load_items(items_path)
    lines = ["## Clips", ""]
    for d in ("speech", "singing"):
        ds = [i for i in items if i.domain == d]
        if not ds:
            continue
        kept = [i for i in ds if not i.excluded]
        st = [abs(12 * np.log2(i.swap_pitch_hz / i.pitch_hz)) for i in kept if i.pitch_hz and i.swap_pitch_hz]
        rt = [abs(np.log2(i.swap_onset_rate / i.onset_rate)) for i in kept if i.onset_rate and i.swap_onset_rate]
        lines += [f"**{d}**: {len(kept)} clips kept of {len(ds)}, from {len({i.performer for i in kept})} performers.",
                  f"- Excluded: {dict(Counter(i.exclude_reason for i in ds if i.excluded)) or 'none'}",
                  f"- Swap source: {dict(Counter(i.swap_relation for i in kept))}"]
        if st:
            lines.append(f"- Swap pitch gap (rough): median {np.median(st):.1f} semitones, "
                         f"{np.mean(np.array(st) <= 1):.0%} within 1 semitone")
        if rt:
            lines.append(f"- Swap tempo gap (rough onset rate): median {100*(2**np.median(rt)-1):.0f}%")
        lines.append("")
    return "\n".join(lines)


def pct(t):
    return f"{100*t[0]:+.1f}% (95% CI {100*t[1]:+.1f} to {100*t[2]:+.1f})"


def to_md(res):
    lines = []
    for (model, dom), r in res.items():
        lines += [f"### {model}, {dom}: **{r['verdict']}**", "",
                  f"{r['n_items']} clips from {r['n_performers']} performers.", "",
                  "| Condition | Bits per second of hidden target |", "|---|---|"]
        names = {"c1_last1s": "1. Last 1 s only", "c2_last10s": "2. Last 10 s",
                 "c3_shuffled": "3. Earlier 9 s shuffled", "c4_swapped": "4. Earlier 9 s from another recording",
                 "c5_rotated": "5. Earlier 9 s rotated (diagnostic)"}
        lines += [f"| {names[c]} | {v:.1f} |" for c, v in r["bits_per_s"].items()]
        lines += [f"| Unigram on 10 s (no model) | {r['baselines_bits_per_s']['unigram on 10 s context']:.1f} |",
                  f"| Bigram on 10 s (no model) | {r['baselines_bits_per_s']['bigram on 10 s context']:.1f} |", "",
                  f"- **10 s vs 1 s: {pct(r['gain_vs_c1'])}**",
                  f"- 10 s vs strongest simple baseline ({r['strongest_baseline']}): {pct(r['gain_vs_strongest'])}",
                  f"- 10 s vs shuffled: {pct(r['gain_vs_c3_shuffled'])}",
                  f"- 10 s vs swapped: {pct(r['gain_vs_c4_swapped'])}",
                  f"- 10 s vs rotated (diagnostic, not in verdict): {pct(r['gain_vs_c5_rotated'])}",
                  "- 10 s vs 1 s, by part of the target: " +
                  "; ".join(f"{b}: {pct(t)}" for b, t in r["gain_vs_c1_by_bin"].items()), ""]
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("scores", nargs="+")
    ap.add_argument("--out", default="results")
    ap.add_argument("--items", help="items.jsonl, to report exclusions and swap matching")
    a = ap.parse_args()
    keep = None
    if a.items:  # only score rows for clips that are kept in the current items file
        from common import load_items
        keep = {i.item_id for i in load_items(a.items) if not i.excluded}
    groups = defaultdict(list)
    for p in a.scores:
        for l in Path(p).read_text().splitlines():
            if l.strip():
                r = json.loads(l)
                if keep is None or r["item_id"] in keep:
                    groups[(r["model"], r["domain"])].append(r)
    res = {k: analyse(v) for k, v in sorted(groups.items()) if len({r["performer"] for r in v}) >= 2}
    Path(a.out).mkdir(parents=True, exist_ok=True)
    Path(a.out, "results.json").write_text(json.dumps({f"{m}|{d}": r for (m, d), r in res.items()}, indent=1))
    md = to_md(res) + ("\n\n" + clips_md(a.items) if a.items else "")
    Path(a.out, "results.md").write_text(md)
    print(md)

"""Pick the clips, find a swap recording for each, and apply the repeat filter.

  python build_items.py --librispeech data/LibriSpeech/test-clean --vocalset data/VocalSet --out work/items.jsonl

Rules (pre-registered in ../LOG.md):
  * a recording needs at least 12.5 s; the 12 s window starts 0.5 s in;
  * at most 3 clips per performer, taken in filename order;
  * the swap lead-in is 9 s from another recording by the same performer,
    from a different chapter (speech) or a different song (singing) when one
    exists, otherwise a different recording from the same chapter/song;
  * excluded: no swap recording, a near-silent target, or a target that
    repeats earlier audio (repeat score > REPEAT_THRESHOLD).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np
import soundfile as sf

from common import (EARLY_S, NEED_S, REPEAT_THRESHOLD, Item, cut, load_mono, repeat_score,
                    rms, save_items, LAST_S, pitch_and_rate)

START_S = 0.5
MAX_PER_PERFORMER = 3
FILTER_SR = 16000
SILENCE_DB = -40.0  # target RMS this far below the window's RMS counts as silent


def duration(p: Path) -> float:
    i = sf.info(str(p))
    return i.frames / i.samplerate


def scan_librispeech(root: Path):
    for f in sorted(root.glob("*/*/*.flac")):
        spk, chap = f.parent.parent.name, f.parent.name
        yield dict(path=f, domain="speech", performer=f"ls-{spk}", group=chap, style="read")


def scan_vocalset(root: Path):
    # VocalSet: <root>/<singer>/excerpts/<technique>/<singer>_<song>_<technique>.wav
    # A few files leave out the singer prefix (e.g. male10/.../caro_vibrato.wav),
    # so the singer comes from the folder name (female9 -> f9, male10 -> m10).
    for f in sorted(root.glob("**/excerpts/**/*.wav")):
        folder = f.parent.parent.parent.name
        singer = folder.replace("female", "f").replace("male", "m")
        parts = f.stem.split("_")
        if parts[0] == singer:
            parts = parts[1:]
        song = parts[0] if parts else f.stem
        yield dict(path=f, domain="singing", performer=f"vs-{singer}", group=song, style=f.parent.name)


def build(recs: list[dict]) -> list[Item]:
    by_perf = defaultdict(list)
    for r in recs:
        r["dur"] = duration(r["path"])
        by_perf[r["performer"]].append(r)
    items = []
    for perf, rs in sorted(by_perf.items()):
        mains = [r for r in rs if r["dur"] >= START_S + NEED_S]
        for r in mains[:MAX_PER_PERFORMER]:
            others = [o for o in rs if o["path"] != r["path"] and o["dur"] >= START_S + EARLY_S]
            diff = [o for o in others if o["group"] != r["group"]]
            same_style = [o for o in diff if o["style"] == r["style"]]
            if same_style:
                sw, rel = same_style[0], "other chapter" if r["domain"] == "speech" else "other song, same style"
            elif diff:
                sw, rel = diff[0], "other chapter" if r["domain"] == "speech" else "other song, other style"
            elif others:
                sw, rel = others[0], "same chapter/song, other recording"
            else:
                sw, rel = None, ""
            iid = f"{perf}-{r['path'].stem}"
            if sw is None:
                items.append(Item(iid, r["domain"], perf, str(r["path"]), START_S, "", 0.0, "", -1.0,
                                  True, "no swap recording"))
                continue
            w = cut(load_mono(r["path"], FILTER_SR), FILTER_SR, START_S, NEED_S)
            t0 = int((EARLY_S + LAST_S) * FILTER_SR)
            quiet = 20 * np.log10(rms(w[t0:]) / rms(w)) < SILENCE_DB
            rep = repeat_score(w, FILTER_SR)
            reason = "silent target" if quiet else ("target repeats earlier audio" if rep > REPEAT_THRESHOLD else "")
            p1, o1 = pitch_and_rate(w[:int(EARLY_S * FILTER_SR)], FILTER_SR)
            p2, o2 = pitch_and_rate(cut(load_mono(sw["path"], FILTER_SR), FILTER_SR, START_S, EARLY_S), FILTER_SR)
            items.append(Item(iid, r["domain"], perf, str(r["path"]), START_S, str(sw["path"]), START_S,
                              rel, round(rep, 4), bool(reason), reason,
                              round(p1, 1), round(p2, 1), round(o1, 2), round(o2, 2)))
    return items


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--librispeech")
    ap.add_argument("--vocalset")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    recs = []
    if a.librispeech:
        recs += list(scan_librispeech(Path(a.librispeech)))
    if a.vocalset:
        recs += list(scan_vocalset(Path(a.vocalset)))
    items = build(recs)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    save_items(items, a.out)
    for d in ("speech", "singing"):
        ds = [i for i in items if i.domain == d]
        kept = [i for i in ds if not i.excluded]
        reasons = defaultdict(int)
        for i in ds:
            if i.excluded:
                reasons[i.exclude_reason] += 1
        print(f"{d}: {len(kept)} kept of {len(ds)} from {len({i.performer for i in kept})} performers; "
              f"excluded {dict(reasons)}")
        st = [abs(12 * np.log2(i.swap_pitch_hz / i.pitch_hz)) for i in kept if i.pitch_hz and i.swap_pitch_hz]
        rt = [abs(np.log2(i.swap_onset_rate / i.onset_rate)) for i in kept if i.onset_rate and i.swap_onset_rate]
        if st:
            print(f"  swap match: median pitch gap {np.median(st):.1f} semitones "
                  f"({np.mean(np.array(st) <= 1):.0%} within 1), median tempo gap {100*(2**np.median(rt)-1):.0f}%")

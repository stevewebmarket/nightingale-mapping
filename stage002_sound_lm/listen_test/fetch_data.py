"""Download the two openly licensed collections (needs Zenodo and OpenSLR access).

  python fetch_data.py --out data

LibriSpeech test-clean: OpenSLR resource 12, CC BY 4.0 (~350 MB).
VocalSet: Zenodo, CC BY 4.0 (several GB; only the song excerpts are used).
"""
from __future__ import annotations

import argparse
import json
import tarfile
import urllib.request
import zipfile
from pathlib import Path

LIBRISPEECH = ["https://www.openslr.org/resources/12/test-clean.tar.gz",
               "https://us.openslr.org/resources/12/test-clean.tar.gz"]
VOCALSET_RECORD = "https://zenodo.org/api/records/1442513"  # VocalSet 1.2; check the record if this moves


def get(urls, dest: Path):
    if dest.exists():
        return dest
    for u in urls:
        try:
            print("downloading", u)
            urllib.request.urlretrieve(u, dest)
            return dest
        except Exception as e:  # try the mirror
            print("  failed:", e)
    raise SystemExit(f"could not download {dest.name}")


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    tgz = get(LIBRISPEECH, out / "test-clean.tar.gz")
    if not (out / "LibriSpeech" / "test-clean").exists():
        with tarfile.open(tgz) as t:
            t.extractall(out, filter="data")
    rec = json.load(urllib.request.urlopen(VOCALSET_RECORD))
    files = [f for f in rec["files"] if f["key"].lower().endswith(".zip")]
    print("VocalSet files:", [(f["key"], f["size"]) for f in files])
    z = get([files[0]["links"]["self"]], out / files[0]["key"])
    vs = out / "VocalSet"
    if not vs.exists():
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                if "/excerpts/" in n and n.endswith(".wav"):
                    zf.extract(n, vs)
    print("done:", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    main(Path(ap.parse_args().out))

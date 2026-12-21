"""Download the two openly licensed collections (needs Zenodo and OpenSLR access).

  python fetch_data.py --out data

LibriSpeech test-clean: OpenSLR resource 12, CC BY 4.0 (~350 MB).
VocalSet: Zenodo, CC BY 4.0 (6 GB zip; only the song excerpts, ~210 MB, are
read, using HTTP range requests so the whole zip is never downloaded).
"""
from __future__ import annotations

import argparse
import io
import json
import tarfile
import time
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


class HTTPRangeFile(io.RawIOBase):
    """Read-only, seekable view of a remote file, fetched with HTTP Range requests."""

    def __init__(self, url: str, size: int):
        self.url, self.size, self.pos = url, size, 0

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos

    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    def readinto(self, b):
        if len(b) == 0 or self.pos >= self.size:
            return 0
        end = min(self.pos + len(b), self.size) - 1
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
        for attempt in range(6):          # Zenodo sometimes answers 504; wait and retry
            try:
                d = urllib.request.urlopen(req, timeout=120).read()
                break
            except Exception:
                if attempt == 5:
                    raise
                time.sleep(5 * 2 ** attempt)
        b[:len(d)] = d
        self.pos += len(d)
        return len(d)


def fix_offset(zf: zipfile.ZipFile, raw, info: zipfile.ZipInfo) -> bool:
    """VocalSet's zip was made on macOS and is over 4 GB, so its stored file
    offsets wrapped at 4 GiB and Python's zipfile misplaces them. Try the
    offset modulo 4 GiB plus each multiple of 4 GiB, and keep the one whose
    local header carries this file's name."""
    name = info.filename.encode()
    for k in range(4):
        off = info.header_offset % (1 << 32) + k * (1 << 32)
        if off + 30 + len(name) > raw.raw.size:
            break
        raw.seek(off)
        h = raw.read(30 + len(name))
        if h[:4] == b"PK\x03\x04" and h[30:] == name:
            info.header_offset = off
            return True
    return False


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    tgz = get(LIBRISPEECH, out / "test-clean.tar.gz")
    if not (out / "LibriSpeech" / "test-clean").exists():
        with tarfile.open(tgz) as t:
            t.extractall(out, filter="data")
    rec = json.load(urllib.request.urlopen(VOCALSET_RECORD))
    files = [f for f in rec["files"] if f["key"].lower().endswith(".zip")]
    print("VocalSet files:", [(f["key"], f["size"]) for f in files])
    f = max(files, key=lambda f: f["size"])          # VocalSet1-2.zip, the current version
    vs = out / "VocalSet"
    if not vs.exists():
        raw = io.BufferedReader(HTTPRangeFile(f["links"]["self"], f["size"]), buffer_size=1 << 20)
        with zipfile.ZipFile(raw) as zf:
            for i in zf.infolist():   # skip macOS "._" resource-fork copies
                n = i.filename
                if "/excerpts/" in n and n.endswith(".wav") and not n.startswith("__MACOSX"):
                    if not fix_offset(zf, raw, i):
                        raise SystemExit(f"could not locate {n} in the zip")
                    zf.extract(i, vs)
    print("done:", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    main(Path(ap.parse_args().out))

"""Download the real, labelled board photos the part namer learns from.

672 photos of 155 real boards (Arduino Mega, Raspberry Pi 3B, Arty, Spartan and
more), every part boxed and labelled: Roboflow 100 "printed-circuit-board",
CC BY 4.0, https://universe.roboflow.com/roboflow-100/printed-circuit-board
(copy at huggingface.co/datasets/LibreYOLO/printed-circuit-board). About 60 MB.
It goes to bench/real/, which git ignores; only what is learned from it is kept.

    python -m bench.get_real_boards
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = "LibreYOLO/printed-circuit-board"
REVISION = "42c76842160bb1a381c820b57d0df8dd798a4282"  # pinned, so everyone gets the same photos
HERE = Path(__file__).with_name("real")


def _get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def _listing() -> list[dict]:
    """Every file in the pinned copy (the list comes 1000 entries a page)."""
    url, out = f"https://huggingface.co/api/datasets/{REPO}/tree/{REVISION}?recursive=1", []
    while url:
        with urllib.request.urlopen(url, timeout=60) as r:
            out += json.loads(r.read())
            nxt = re.search(r'<([^>]+)>;\s*rel="next"', r.headers.get("Link", ""))
        url = nxt and nxt.group(1)
    return out


def main():
    files = _listing()
    want = [f for f in files if f["type"] == "file" and (f["path"] == "data.yaml" or f["path"].split("/")[-2:-1] in (["images"], ["labels"]))]
    todo = [f for f in want if not (HERE / f["path"]).exists() or (HERE / f["path"]).stat().st_size != f["size"]]
    print(f"{len(want)} files, {sum(f['size'] for f in want) / 1e6:.0f} MB; {len(todo)} to download into {HERE}")

    def fetch(f):
        out = HERE / f["path"]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(_get(f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/{f['path']}"))

    with ThreadPoolExecutor(8) as pool:
        for i, _ in enumerate(pool.map(fetch, todo), 1):
            if i % 100 == 0:
                print(f"  {i}/{len(todo)}", flush=True)
    bad = [f["path"] for f in want if (HERE / f["path"]).stat().st_size != f["size"]]
    if bad:
        sys.exit(f"{len(bad)} files came down the wrong size, e.g. {bad[0]}; run again")
    print("Done.")


if __name__ == "__main__":
    main()

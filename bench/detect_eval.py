"""How well does Find all parts find and name the parts, on real boards and drawn ones?

Runs the app's own path on every photo and compares it with the labels:

  detector    boardcheck/detect.py (the network trained by bench/train_detector.py)
  boxes only  suggest.find_parts, which the app used before: boxes from colour, no names

A box is on a part when it overlaps a labelled part with IoU > 0.5 (each part
counted once), and named right when its name is the part's. Boxes over labels
the app does not use (bench/real_boards.py) count neither way.

    python -m bench.detect_eval dev     # real dev boards, drawn boards 500..539: while designing
    python -m bench.detect_eval final   # real final boards, drawn boards 900..959: once, at the end
    python -m bench.detect_eval final --drawn   # the drawn boards only, busy photos apart
"""
from __future__ import annotations

import sys
from collections import Counter

import numpy as np

from bench import real_boards as R
from boardcheck import detect as D

# The drawn boards' kinds, in the detector's kinds.
SYN_MAP = {"resistor": "resistor", "capacitor": "capacitor", "diode": "diode", "led": "led",
           "soic": "chip", "qfp": "chip", "electrolytic": "capacitor", "inductor": "inductor",
           "crystal": "crystal", "header": "connector", "usb": "connector", "button": "button",
           "sot": "transistor"}


def _ious(a, b) -> np.ndarray:
    """IoU of every box in a with every box in b (x, y, w, h)."""
    a, b = np.asarray(a, float).reshape(-1, 4), np.asarray(b, float).reshape(-1, 4)
    ix = np.clip(np.minimum(a[:, None, 0] + a[:, None, 2], b[None, :, 0] + b[None, :, 2]) - np.maximum(a[:, None, 0], b[None, :, 0]), 0, None)
    iy = np.clip(np.minimum(a[:, None, 1] + a[:, None, 3], b[None, :, 1] + b[None, :, 3]) - np.maximum(a[:, None, 1], b[None, :, 1]), 0, None)
    inter = ix * iy
    return inter / (a[:, None, 2] * a[:, None, 3] + b[None, :, 2] * b[None, :, 3] - inter + 1e-9)


def score_photo(dets, truth) -> Counter:
    """Count one photo. dets: [(box, name or None, score)]; truth: [(box, kind)]."""
    parts = [(b, D.SHOWN[k]) for b, k in truth if k not in (None, "none")]
    unused = [b for b, k in truth if k is None]
    t = Counter(parts=len(parts), **{"big parts": sum(min(b[2], b[3]) >= 16 for b, _ in parts)})
    on_part = _ious([d[0] for d in dets], [b for b, _ in parts])
    on_unused = _ious([d[0] for d in dets], unused).max(1, initial=0)
    taken = np.zeros(len(parts), bool)
    for i, (box, name, _) in enumerate(dets):
        o = np.where(taken, -1, on_part[i]) if len(parts) else np.zeros(0)
        j = int(o.argmax()) if len(o) else -1
        if j >= 0 and o[j] > .5:
            taken[j] = True
            t["boxes"] += 1
            t["found"] += 1
            t["found big"] += min(parts[j][0][2], parts[j][0][3]) >= 16
            t["right"] += name == parts[j][1]
            t["unnamed"] += name is None
            if name and name != parts[j][1]:
                t[f"{parts[j][1]} called {name}"] += 1
        elif on_unused[i] <= .3:
            t["boxes"] += 1
            t["off part"] += 1
    for q, (b, name) in enumerate(parts):
        t[f"n {name}"] += 1
        t[f"found {name}"] += bool(taken[q])
    return t


def report(t: Counter) -> str:
    n, b, f = max(1, t["parts"]), max(1, t["boxes"]), max(1, t["found"])
    return (f"{t['found']}/{t['parts']} parts boxed ({t['found'] / n:.0%}; "
            f"{t['found big'] / max(1, t['big parts']):.0%} of parts 16 px and up), "
            f"{t['right'] / f:.0%} of those named right, {t['unnamed'] / f:.0%} left unnamed; "
            f"{t['off part']} of {t['boxes']} boxes on no part ({t['off part'] / b:.0%})")


def detector_path(img):
    return [(b, name, 1.0) for b, name in D.parts_on(img)]


def boxes_only_path(img):
    """Find all parts before the detector: boxes from colour alone, no names."""
    from boardcheck.suggest import find_parts
    return [(b, None, 1.0) for b in find_parts(img)]


def real_photos(which):
    for p in R.split()[which]:
        yield R.photo(p)


def drawn_photos(seeds, busy=None):
    """Each drawn board photographed four ways (easy, line, harsh, redraw), then held small
    in a busy photo. busy=True gives only the busy photos, False only the other four."""
    from bench import synth
    for seed in seeds:
        b = synth.make_board(seed)
        img = synth.render(b)
        shots = [synth.capture(img, synth.LEVELS[level], seed * 11 + i)
                 for i, level in enumerate(("easy", "line", "harsh", "redraw"))]
        for i, (ph, M) in enumerate(shots + [synth.in_clutter(img, seed)]):
            if busy is None or busy == (i == 4):
                yield ph, [(synth.moved(p.box, M), SYN_MAP[p.kind]) for p in b.parts]


def run(path, photos) -> Counter:
    tot = Counter()
    for img, truth in photos:
        tot += score_photo(path(img), truth)
    return tot


def by_kind(t: Counter) -> str:
    kinds = sorted((k[2:] for k in t if k.startswith("n ")), key=lambda k: -t[f"n {k}"])
    return ", ".join(f"{k} {t[f'found {k}'] / t[f'n {k}']:.0%} of {t[f'n {k}']}" for k in kinds)


def mixups(t: Counter, top=6) -> str:
    return ", ".join(f"{k} ×{v}" for k, v in Counter({k: v for k, v in t.items() if " called " in k}).most_common(top))


def main(which, drawn_only=False):
    seeds = range(500, 540) if which == "dev" else range(900, 960)
    if drawn_only:  # the same photos as below, split by kind of photo
        for busy in (False, True):
            t = run(detector_path, drawn_photos(seeds, busy))
            print(f"Drawn boards {seeds.start}..{seeds.stop - 1}, {'held small in a busy photo' if busy else 'filling the frame'}: {report(t)}")
        return
    real = run(detector_path, real_photos(which))
    print(f"Real boards ({which}), detector: {report(real)}")
    print(f"   boxed, by kind: {by_kind(real)}")
    print(f"   most common wrong names: {mixups(real)}")
    print(f"Real boards ({which}), boxes only: {report(run(boxes_only_path, real_photos(which)))}")
    drawn = run(detector_path, drawn_photos(seeds))
    print(f"Drawn boards {seeds.start}..{seeds.stop - 1}, detector: {report(drawn)}")
    print(f"   most common wrong names: {mixups(drawn)}")
    print(f"Drawn boards {seeds.start}..{seeds.stop - 1}, boxes only: {report(run(boxes_only_path, drawn_photos(seeds)))}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "dev", "--drawn" in sys.argv)

"""Does the missing-part check hold up on photos of real boards?

Nobody publishes photos of one real board with and without a part, so this makes
the closest thing from the real, labelled photos (bench/get_real_boards.py):

  good board   a real photo, as it is
  parts        up to 12 of its labelled parts, 12 px and up (the photos are 640 px)
  complete     the same photo photographed again (bench/synth.capture: moved, tilted,
               relit, blurred, noisy, recompressed), nothing removed
  missing      one to three of the named parts painted out with the board around
               them (cv2.inpaint), then photographed again the same way

The app's own path judges every photo (boardcheck/pipeline.check_photo with the
shipped model.json). Nothing here was used to fit that model.

What this measures fairly: false alarms on real board texture when the capture
changes, and whether alignment holds on real boards. What it flatters: a painted-
out part is smoother than a real empty footprint, which keeps its pads and solder.

    python -m bench.real_check dev     # while designing
    python -m bench.real_check final   # once, at the end
"""
from __future__ import annotations

import sys
from collections import Counter

import cv2
import numpy as np

from bench import real_boards as R
from bench import synth
from boardcheck.decide import CHECK, MISSING, PRESENT, Model
from boardcheck.pipeline import Reference, check_photo

LEVELS = ("easy", "line", "harsh")
MIN_SIDE, MOST = 12, 12


def named_parts(truth, seed: int) -> list[dict]:
    """Up to MOST labelled parts, MIN_SIDE px and up, none touching another."""
    boxes = [b for b, k in truth if k not in (None, "none") and min(b[2], b[3]) >= MIN_SIDE]
    order = np.random.default_rng(seed).permutation(len(boxes))
    kept: list[tuple] = []
    for i in order:
        x, y, w, h = boxes[i]
        if all(x + w + 4 < a or a + c + 4 < x or y + h + 4 < b or b + d + 4 < y for a, b, c, d in kept):
            kept.append(boxes[i])
        if len(kept) == MOST:
            break
    return [dict(id=f"p{i}", name=f"P{i + 1}", x=float(x), y=float(y), w=float(w), h=float(h))
            for i, (x, y, w, h) in enumerate(kept)]


def painted_out(img: np.ndarray, parts: list[dict]) -> np.ndarray:
    """The photo with these parts replaced by the board around them."""
    hole = np.zeros(img.shape[:2], np.uint8)
    for p in parts:
        x0, y0 = int(p["x"]) - 2, int(p["y"]) - 2
        x1, y1 = int(np.ceil(p["x"] + p["w"])) + 2, int(np.ceil(p["y"] + p["h"])) + 2
        hole[max(0, y0):y1, max(0, x0):x1] = 255
    return cv2.inpaint(img, hole, 4, cv2.INPAINT_TELEA)


def run(which: str) -> dict[str, Counter]:
    model, out = Model.load(), {level: Counter() for level in LEVELS}
    for n, path in enumerate(R.split()[which]):
        img, truth = R.photo(path)
        parts = named_parts(truth, seed=n)
        if len(parts) < 3:
            continue
        ref = Reference(img, parts)
        r = np.random.default_rng(1000 + n)
        gone = {p["id"] for p in r.choice(parts, size=int(r.integers(1, 4)), replace=False)}
        without = painted_out(img, [p for p in parts if p["id"] in gone])
        for i, level in enumerate(LEVELS):
            t = out[level]
            for kind, shot, missing in (("complete", img, set()), ("missing", without, gone)):
                photo, _ = synth.capture(shot, synth.LEVELS[level], seed=n * 31 + i * 7 + (kind == "missing"))
                res = check_photo(ref, photo, model)
                t[f"{kind} photos"] += 1
                if res.status == "unreadable":
                    t[f"{kind} refused"] += 1
                    continue
                wrong = False
                for p in res.parts:
                    really = MISSING if p.id in missing else PRESENT
                    t[f"{really} said {p.verdict}"] += 1
                    wrong |= (p.verdict == MISSING) != (really == MISSING) and p.verdict != CHECK
                t[f"{kind} right"] += not wrong and (res.status != "ok" if missing else res.status != "missing")
                t[f"{kind} green OK"] += res.status == "ok"
    return out


def report(which: str, out: dict[str, Counter]) -> str:
    lines = [f"Real boards ({which}): each photo checked against itself photographed again, "
             "complete and with 1 to 3 named parts painted out.", "",
             "| Capture | Complete photos: no part called missing | shown green OK | Parts in place called missing | "
             "sent to check by eye | Painted-out parts called missing | sent to check by eye | called in place | Photos refused |",
             "|---|---|---|---|---|---|---|---|---|"]
    for level, t in out.items():
        here = t[f"{PRESENT} said {PRESENT}"] + t[f"{PRESENT} said {CHECK}"] + t[f"{PRESENT} said {MISSING}"]
        gone = t[f"{MISSING} said {PRESENT}"] + t[f"{MISSING} said {CHECK}"] + t[f"{MISSING} said {MISSING}"]
        judged = t["complete photos"] - t["complete refused"]
        lines.append(f"| {level} | {t['complete right']} of {judged} | {t['complete green OK']} of {judged} | "
                     f"{t[f'{PRESENT} said {MISSING}']} of {here} | {t[f'{PRESENT} said {CHECK}']} | "
                     f"{t[f'{MISSING} said {MISSING}']} of {gone} | {t[f'{MISSING} said {CHECK}']} | "
                     f"{t[f'{MISSING} said {PRESENT}']} | {t['complete refused'] + t['missing refused']} of "
                     f"{t['complete photos'] + t['missing photos']} |")
    return "\n".join(lines)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "dev"
    print(report(which, run(which)))

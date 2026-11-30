"""Find and name the parts on a board photo with a small trained network.

The network (parts.onnx, about 6 MB) was trained by bench/train_detector.py on
554 photos of 134 real boards, every part boxed and labelled by people
(Roboflow 100 "printed-circuit-board", CC BY 4.0), plus drawn boards from
bench/synth.py. For each spot on the board it gives a score per kind of part
and the size of the part centred there; a part is a spot that scores higher
than its neighbours and than `sure`.

It runs through OpenCV, so the app needs no deep-learning library. It looks at
the photo twice: first the whole photo, scaled to SIZE pixels on its long side;
then, when the parts it found sit in a small area (a board held small in a busy
photo), only that area, zoomed in, so small parts are big enough to see.
"""
from __future__ import annotations

import json
import threading
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

# The kinds the network tells apart, and the name the user sees for each.
CLASSES = ("resistor", "capacitor", "chip", "connector", "transistor", "led", "diode",
           "button", "switch", "inductor", "crystal", "jumper")
SHOWN = {"resistor": "Resistor", "capacitor": "Capacitor", "chip": "Chip", "connector": "Connector",
         "transistor": "Transistor", "led": "LED", "diode": "Diode", "button": "Button",
         "switch": "Switch", "inductor": "Inductor", "crystal": "Crystal", "jumper": "Jumper"}
SIZE = 640   # the network sees the board at this many pixels on its long side
STRIDE = 4   # one output cell per 4x4 input pixels
PAD = 114    # grey used to fill the square around a board that is not square
MIN_SIDE = 4  # pixels: the smallest part the app can check (server.PartIn)
_DIR = Path(__file__).parent
MODEL, INFO = _DIR / "parts.onnx", _DIR / "parts.json"


def letterbox(img: np.ndarray, size: int = SIZE) -> tuple[np.ndarray, float]:
    """img scaled to `size` on its long side, padded to a size x size square."""
    s = size / max(img.shape[:2])
    small = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    out = np.full((size, size, 3), PAD, np.uint8)
    out[:small.shape[0], :small.shape[1]] = small
    return out, s


def decode(out: np.ndarray, sure: float, top: int = 800, overlap: float = .5):
    """Network output (len(CLASSES) score maps + 4 size maps) -> [(x, y, w, h, class, score)].

    Boxes are in the pixels of the square the network saw. A spot is a part when
    its score is the highest in its 3x3 neighbourhood and at least `sure`; of two
    boxes that overlap a lot, only the higher scoring one is kept.
    """
    C = len(CLASSES)
    heat, reg = out[:C], out[C:C + 4]
    peaks = heat * (heat >= np.stack([cv2.dilate(h, np.ones((3, 3), np.uint8)) for h in heat]))
    best = peaks.max(0)
    ys, xs = np.nonzero(best >= sure)
    if not len(ys):
        return []
    order = np.argsort(-best[ys, xs])[:top]
    ys, xs = ys[order], xs[order]
    cls, score = peaks[:, ys, xs].argmax(0), best[ys, xs]
    cx, cy = (xs + reg[0, ys, xs]) * STRIDE, (ys + reg[1, ys, xs]) * STRIDE
    w, h = np.exp(np.clip(reg[2, ys, xs], 0, 7)), np.exp(np.clip(reg[3, ys, xs], 0, 7))
    boxes = np.stack([cx - w / 2, cy - h / 2, w, h], 1)
    keep = cv2.dnn.NMSBoxes(boxes.tolist(), score.tolist(), sure, overlap)
    keep = np.array(keep, int).ravel()
    return [(*boxes[i], int(cls[i]), float(score[i])) for i in keep]


class Detector:
    def __init__(self, model: Path = MODEL, info: Path = INFO):
        self.net = cv2.dnn.readNetFromONNX(str(model))
        self.lock = threading.Lock()  # one network, and the server answers requests on several threads
        meta = json.loads(info.read_text())
        if tuple(meta["classes"]) != CLASSES:
            raise ValueError("parts.onnx was trained for other kinds; run bench/train_detector.py")
        self.sure = float(meta["sure"])

    def raw(self, square: np.ndarray) -> np.ndarray:
        """Network output for one SIZE x SIZE BGR image."""
        blob = cv2.dnn.blobFromImage(square, 1 / 255, swapRB=True)
        with self.lock:
            self.net.setInput(blob)
            return self.net.forward()[0].copy()

    def find(self, img: np.ndarray, region=None, sure: float | None = None):
        """[(box x, y, w, h in img pixels, shown name, score)] for the parts inside `region`
        (x0, y0, x1, y1; the whole photo when None), best first."""
        H, W = img.shape[:2]
        x0, y0, x1, y1 = region or (0, 0, W, H)
        square, s = letterbox(img[y0:y1, x0:x1])
        out = []
        for x, y, w, h, c, score in decode(self.raw(square), self.sure if sure is None else sure):
            bx, by = max(0.0, x / s), max(0.0, y / s)
            bw, bh = min(w / s, (x1 - x0) - bx), min(h / s, (y1 - y0) - by)
            if bw >= MIN_SIDE and bh >= MIN_SIDE:
                out.append(((x0 + bx, y0 + by, bw, bh), SHOWN[CLASSES[c]], score))
        return out


@lru_cache(maxsize=1)
def detector() -> Detector:
    """The trained detector, loaded once."""
    if not MODEL.exists():
        raise FileNotFoundError(f"{MODEL} is missing: get it with git, or train it with bench/train_detector.py")
    return Detector()


def board_area(found, W: int, H: int):
    """(x0, y0, x1, y1) around the parts found on the whole photo, with a margin, or
    None when they are too few to tell or already cover half the photo or more."""
    if len(found) < 5:
        return None
    a = np.array([b for b, _, _ in found])
    x0, y0 = np.percentile(a[:, 0], 3), np.percentile(a[:, 1], 3)  # a few strays do not count
    x1, y1 = np.percentile(a[:, 0] + a[:, 2], 97), np.percentile(a[:, 1] + a[:, 3], 97)
    m = .1 * max(x1 - x0, y1 - y0)
    r = int(max(0, x0 - m)), int(max(0, y0 - m)), int(min(W, x1 + m)), int(min(H, y1 + m))
    return r if (r[2] - r[0]) * (r[3] - r[1]) < .5 * W * H else None


def parts_on(img: np.ndarray, taken=()) -> list[tuple[tuple, str]]:
    """[(box, name)] for every part found on the board, in reading order,
    leaving out boxes that overlap a part already named (`taken`)."""
    from .suggest import _overlaps
    det = detector()
    found = det.find(img)
    area = board_area(found, img.shape[1], img.shape[0])
    if area:
        found = det.find(img, area)
    found = [(b, name) for b, name, _ in found if not any(_overlaps(b, t) for t in taken)]
    row = max(8.0, float(np.median([b[3] for b, _ in found]))) if found else 1.0
    found.sort(key=lambda f: (int((f[0][1] + f[0][3] / 2) // (2 * row)), f[0][0]))
    return found


def iou(a, b) -> float:
    ix = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])) * max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    return ix / (a[2] * a[3] + b[2] * b[3] - ix + 1e-9)


def at(found, x: float, y: float):
    """The smallest found (box, name) with (x, y) inside it, or None."""
    inside = [f for f in found if f[0][0] <= x <= f[0][0] + f[0][2] and f[0][1] <= y <= f[0][1] + f[0][3]]
    return min(inside, key=lambda f: f[0][2] * f[0][3], default=None)


def name_of(found, box) -> str | None:
    """The name of the found part that a box drawn by hand covers best (IoU > 0.3), or None."""
    best = max(found, key=lambda f: iou(f[0], box), default=None)
    return best[1] if best and iou(best[0], box) > .3 else None


__all__ = ["CLASSES", "SHOWN", "SIZE", "STRIDE", "Detector", "at", "board_area", "decode", "detector",
           "iou", "letterbox", "name_of", "parts_on"]

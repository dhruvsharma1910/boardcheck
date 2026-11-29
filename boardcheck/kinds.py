"""What kind of part is in a box: a resistor, a chip, an LED, ...

Find all parts gives boxes; this names each one by its kind ("Resistor 3",
"Chip 1") so that the user does not have to. It is a small neural network (one
hidden layer) over measurements of the box: its shape, its size next to the
other parts on the board, the edges inside it, and its colours next to the
board's. The weights live in kinds.json, written by bench/fit_kinds.py.

It learned from drawn boards only (bench/synth.py), so on a real board it
will sometimes be wrong. When it is not sure, or thinks the box is not a part
at all, it gives no name and the box stays "Part n".
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from .imaging import fit_long, to_lab

_FILE = Path(__file__).with_name("kinds.json")
# The classes the network tells apart, and the name the user sees for each.
KINDS = ("resistor", "capacitor", "diode", "led", "soic", "qfp", "electrolytic", "inductor",
         "crystal", "header", "usb", "button", "sot", "none")
SHOWN = {"resistor": "Resistor", "capacitor": "Capacitor", "diode": "Diode", "led": "LED",
         "soic": "Chip", "qfp": "Chip", "electrolytic": "Capacitor", "inductor": "Inductor",
         "crystal": "Crystal", "header": "Header", "usb": "Socket", "button": "Button",
         "sot": "Transistor", "none": None}
SIDE = 24
CELL, BINS = 6, 9
_CELL = ((np.arange(SIDE)[:, None] // CELL) * (SIDE // CELL) + np.arange(SIDE)[None, :] // CELL) * BINS


def _hog(gray: np.ndarray) -> np.ndarray:
    """Histograms of edge directions in 6x6 cells, normalised over 2x2 cells (HOG)."""
    g = gray.astype(np.float32)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=1), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=1)
    b = np.minimum((np.mod(np.arctan2(gy, gx), np.pi) / np.pi * BINS).astype(int), BINS - 1)
    n = SIDE // CELL
    cells = np.bincount((_CELL + b).ravel(), np.hypot(gx, gy).ravel(), n * n * BINS).reshape(n, n, BINS)
    out = []
    for i in range(n - 1):
        for j in range(n - 1):
            v = cells[i:i + 2, j:j + 2].ravel()
            v = np.minimum(v / (np.linalg.norm(v) + 1e-3), .2)
            out.append(v / (np.linalg.norm(v) + 1e-3))
    return np.concatenate(out)


def board_colour(img: np.ndarray) -> np.ndarray:
    """The board's colour (Lab), found the same way Find all parts finds the board."""
    from .suggest import _find_board  # suggest imports nothing from here
    small = fit_long(img, 1000) if max(img.shape[:2]) > 1000 else img
    return np.asarray(_find_board(to_lab(cv2.bilateralFilter(small, 7, 30, 5)))[0], np.float32)


def _look(crop_lab: np.ndarray, board: np.ndarray) -> np.ndarray:
    """Edges and colours of one crop, the long side already horizontal."""
    L = crop_lab[..., 0]
    gray = np.clip(L * 2.55, 0, 255).astype(np.uint8)
    flips = (gray, gray[::-1], gray[:, ::-1], gray[::-1, ::-1])  # a part can sit either way round
    hog = np.mean([_hog(g) for g in flips], axis=0)
    d = np.linalg.norm(crop_lab - board, axis=2)
    chroma = np.hypot(crop_lab[..., 1], crop_lab[..., 2])
    sat = chroma > 18
    hue = crop_lab[..., 1:][sat].mean(0) / 40 if sat.any() else np.zeros(2)
    centre = d[SIDE // 4:-SIDE // 4, SIDE // 4:-SIDE // 4]
    rows = np.sort(L.mean(1).reshape(4, -1).mean(1))  # light/dark bands across the part
    cols = np.sort(L.mean(0).reshape(4, -1).mean(1))
    colour = np.array([L.mean() / 100, L.std() / 50, (L - board[0]).mean() / 50,
                       (d < 16).mean(), (d > 40).mean(), centre.mean() / 60, (L > 70).mean(), (L < 22).mean(),
                       sat.mean(), chroma.mean() / 40, *hue, *(rows / 100), *(cols / 100)], np.float32)
    return np.concatenate([hog, colour])


def features(img_lab: np.ndarray, box, board: np.ndarray, typical: float) -> np.ndarray:
    """All measurements of one box. `typical` is the median side of the parts on this board."""
    H, W = img_lab.shape[:2]
    x, y, w, h = box
    x0, y0 = int(max(0, np.floor(x))), int(max(0, np.floor(y)))
    x1, y1 = int(min(W, np.ceil(x + w))), int(min(H, np.ceil(y + h)))
    crop = img_lab[y0:max(y1, y0 + 1), x0:max(x1, x0 + 1)]
    if crop.shape[0] > crop.shape[1]:
        crop = crop.transpose(1, 0, 2)
    crop = cv2.resize(crop, (SIDE, SIDE), interpolation=cv2.INTER_AREA)
    long_, short = max(w, h, 1.0), max(min(w, h), 1.0)
    shape = np.array([np.log(long_ / short), np.log(np.sqrt(long_ * short) / typical),
                      np.log(long_ / typical), np.log(short / typical)], np.float32)
    return np.concatenate([shape, _look(crop, board)])


def typical_side(boxes) -> float:
    return float(np.median([np.sqrt(max(1.0, b[2] * b[3])) for b in boxes])) if len(boxes) else 1.0


class KindModel:
    def __init__(self, d: dict):
        self.mean, self.scale = np.array(d["mean"], np.float32), np.array(d["scale"], np.float32)
        self.w1, self.b1 = np.array(d["w1"], np.float32), np.array(d["b1"], np.float32)
        self.w2, self.b2 = np.array(d["w2"], np.float32), np.array(d["b2"], np.float32)
        self.sure = float(d["sure"])
        if tuple(d["kinds"]) != KINDS:
            raise ValueError("kinds.json was fitted for other classes; run bench/fit_kinds.py")

    @classmethod
    def load(cls, path: Path = _FILE):
        return cls(json.loads(path.read_text()))

    def probabilities(self, X: np.ndarray) -> np.ndarray:
        z = (np.atleast_2d(X) - self.mean) / self.scale
        a = np.maximum(0, z @ self.w1 + self.b1) @ self.w2 + self.b2
        e = np.exp(a - a.max(1, keepdims=True))
        return e / e.sum(1, keepdims=True)

    def names(self, P: np.ndarray) -> list[tuple[str | None, float]]:
        """The shown name per row, or None when the network is not sure enough."""
        shown = sorted({v for v in SHOWN.values() if v})
        out = []
        for p in P:
            by = {s: sum(p[i] for i, k in enumerate(KINDS) if SHOWN[k] == s) for s in shown}
            best = max(by, key=by.get)
            out.append((best, float(by[best])) if by[best] >= self.sure and by[best] > p[-1] else (None, float(by[best])))
        return out


_model: KindModel | None = None


def guess(img: np.ndarray, boxes, context=(), board=None) -> list[tuple[str | None, float]]:
    """(name, confidence) for each box. `context` is every other part box on the board."""
    global _model
    if not len(boxes):
        return []
    _model = _model or KindModel.load()
    lab = to_lab(img)
    board = board_colour(img) if board is None else board
    typical = typical_side(list(boxes) + list(context))
    X = np.stack([features(lab, b, board, typical) for b in boxes])
    return _model.names(_model.probabilities(X))


__all__ = ["KINDS", "SHOWN", "KindModel", "features", "guess", "board_colour", "typical_side"]

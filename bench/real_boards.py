"""The real, labelled board photos (bench/get_real_boards.py), read for training.

The photo set has 34 labels. Each is mapped to the kind the app names it by
(boardcheck/detect.py), to "none" (bare-board features such as pads and test
points, which are not parts), or left out (too few examples to learn from, or
labels nobody could check, such as "Unknown Unlabeled").

Boards are kept apart by name, never by photo: the same board photographed
twice must not end up on both sides. The set's own valid and test folders
share three boards with its train folder; those three count as training.

  training  every board in train/, plus the three shared ones
  dev       the other boards in valid/   (looked at while designing)
  final     the other boards in test/    (run once, at the end)
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import cv2

HERE = Path(__file__).with_name("real")
MAP = {
    "Resistor": "resistor", "Resistor Jumper": "resistor", "Resistor Network": "resistor",
    "Capacitor": "capacitor", "Capacitor Jumper": "capacitor", "Electrolytic Capacitor": "capacitor",
    "IC": "chip", "iC": "chip",
    "Connector": "connector", "Pins": "connector",
    "Transistor": "transistor", "Led": "led", "Diode": "diode", "Zener Diode": "diode",
    "Button": "button", "Switch": "switch",
    "Inductor": "inductor", "Ferrite Bead": "inductor",
    "Clock": "crystal", "Jumper": "jumper",
    "Test Point": "none", "Pads": "none",
}
MIN_SIDE = 8  # pixels in the 640-pixel photos; smaller parts are a blur of a few pixels


def board_of(path: Path) -> str:
    """'Arty_Top_jpg.rf.9c4e....jpg' -> 'Arty_Top'."""
    return re.sub(r"(_(jpg|jpeg|png|JPG))+\.rf\.[0-9a-f]+\.jpg$", "", path.name)


@lru_cache(maxsize=None)
def _labels() -> tuple[str, ...]:
    return tuple(l.strip()[2:].strip("'") for l in (HERE / "data.yaml").read_text().splitlines() if l.startswith("- "))


def _images(folder: str) -> list[Path]:
    return sorted((HERE / folder / "images").glob("*.jpg"))


def split() -> dict[str, list[Path]]:
    if not (HERE / "data.yaml").exists():
        raise SystemExit("No real photos yet: run  python -m bench.get_real_boards")
    train_boards = {board_of(p) for p in _images("train")}
    return {
        "train": _images("train") + [p for f in ("valid", "test") for p in _images(f) if board_of(p) in train_boards],
        "dev": [p for p in _images("valid") if board_of(p) not in train_boards],
        "final": [p for p in _images("test") if board_of(p) not in train_boards],
    }


def photo(path: Path):
    """(photo, [(box x, y, w, h in pixels, kind)]); kind None = a label the app does not use."""
    img = cv2.imread(str(path))
    H, W = img.shape[:2]
    names, out = _labels(), []
    for line in (path.parent.parent / "labels" / (path.stem + ".txt")).read_text().splitlines():
        p = line.split()
        if len(p) != 5:
            continue
        cx, cy, w, h = float(p[1]) * W, float(p[2]) * H, float(p[3]) * W, float(p[4]) * H
        out.append(((cx - w / 2, cy - h / 2, w, h), MAP.get(names[int(p[0])])))
    return img, out

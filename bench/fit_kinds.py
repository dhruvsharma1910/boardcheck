"""Teach boardcheck/kinds.py what each kind of part looks like.

  train boards  2000..2199   the network learns from these
  dev boards    500..539     looked at while designing (bench/kind_eval.py)

Each board is photographed four ways (easy, line, harsh, redraw light and
camera) and once held small in a busy photo. Every box Find all parts draws is
a sample: the kind of the part under it, or "none" when no part is there. The
true boxes, drawn a little sloppily, are samples too, so kinds that Find all
parts misses are still learned. Writes boardcheck/kinds.json.

    python -m bench.fit_kinds
"""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from bench import synth
from boardcheck import kinds as K
from boardcheck.imaging import to_lab
from boardcheck.suggest import find_parts

TRAIN, DEV = range(2000, 2200), range(500, 540)
# How sure the network must be before a part gets a name. On drawn boards the
# bar hardly matters (93.7% of boxes named at 0.4, 92.8% at 0.9, half the dev
# boards), so it is set high: on a real board more unfamiliar parts stay "Part n".
SURE = 0.9
OUT = Path(K.__file__).with_name("kinds.json")


def iou(a, b):
    ix = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])) * max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    return ix / (a[2] * a[3] + b[2] * b[3] - ix + 1e-9)


def moved(box, M):
    """A board box after the camera moved it (M is 3x3 or 2x3)."""
    x, y, w, h = box
    pts = np.float32([[[x, y], [x + w, y], [x + w, y + h], [x, y + h]]])
    q = (cv2.perspectiveTransform(pts, M) if M.shape == (3, 3) else cv2.transform(pts, M))[0]
    return (q[:, 0].min(), q[:, 1].min(), np.ptp(q[:, 0]), np.ptp(q[:, 1]))


def photos(seed):
    """(photo, [(true box, kind)]) for one board, five ways."""
    b = synth.make_board(seed)
    img = synth.render(b)
    out = []
    for i, level in enumerate(("easy", "line", "harsh", "redraw")):
        ph, M = synth.capture(img, synth.LEVELS[level], seed * 11 + i)
        out.append((ph, [(moved(p.box, M), p.kind) for p in b.parts]))
    ph, M = synth.in_clutter(img, seed)
    out.append((ph, [(moved(p.box, M), p.kind) for p in b.parts]))
    return out


def samples(seed, sloppy=True):
    """Features and labels from one board. Labels index K.KINDS."""
    r = np.random.default_rng(seed + 31)
    X, y, src = [], [], []
    for ph, truth in photos(seed):
        found = find_parts(ph)
        lab, board = to_lab(ph), K.board_colour(ph)
        typical = K.typical_side(found)
        for f in found:
            best = max(truth, key=lambda t: iou(f, t[0]))
            o = iou(f, best[0])
            kind = best[1] if o > .5 else "none" if o < .15 else None
            if kind:
                X.append(K.features(lab, f, board, typical)); y.append(K.KINDS.index(kind)); src.append(0)
        if sloppy:
            for (x, yy, w, h), kind in truth:
                j = lambda n: r.uniform(-.08, .12) * n
                box = (x - j(w), yy - j(h), w * (1 + r.uniform(-.1, .2)), h * (1 + r.uniform(-.1, .2)))
                X.append(K.features(lab, box, board, typical)); y.append(K.KINDS.index(kind)); src.append(1)
    return np.array(X, np.float32), np.array(y), np.array(src)


def gather(seeds, sloppy=True):
    with ProcessPoolExecutor() as pool:
        parts = list(pool.map(samples, seeds, [sloppy] * len(seeds)))
    return (np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]),
            np.concatenate([p[2] for p in parts]))


def fit(X, y, hidden=64, epochs=60, lr=3e-3, decay=1e-4, seed=0):
    """One hidden layer, softmax, Adam, classes weighted so rare kinds count."""
    r = np.random.default_rng(seed)
    mean, scale = X.mean(0), X.std(0) + 1e-6
    Z = (X - mean) / scale
    n, d, k = len(Z), Z.shape[1], len(K.KINDS)
    count = np.bincount(y, minlength=k).astype(float)
    weight = np.where(count > 0, (count.sum() / np.maximum(count, 1) / k) ** .5, 0)
    P = dict(w1=r.normal(0, np.sqrt(2 / d), (d, hidden)), b1=np.zeros(hidden),
             w2=r.normal(0, np.sqrt(1 / hidden), (hidden, k)), b2=np.zeros(k))
    m = {a: np.zeros_like(v) for a, v in P.items()}
    v2 = {a: np.zeros_like(v) for a, v in P.items()}
    t = 0
    for epoch in range(epochs):
        order = r.permutation(n)
        for s in range(0, n, 256):
            i = order[s:s + 256]
            h = Z[i] @ P["w1"] + P["b1"]
            a = np.maximum(0, h)
            o = a @ P["w2"] + P["b2"]
            e = np.exp(o - o.max(1, keepdims=True))
            p = e / e.sum(1, keepdims=True)
            g = p.copy()
            g[np.arange(len(i)), y[i]] -= 1
            g *= weight[y[i]][:, None] / len(i)
            G = dict(w2=a.T @ g + decay * P["w2"], b2=g.sum(0))
            gh = (g @ P["w2"].T) * (h > 0)
            G.update(w1=Z[i].T @ gh + decay * P["w1"], b1=gh.sum(0))
            t += 1
            for key in P:
                m[key] = .9 * m[key] + .1 * G[key]
                v2[key] = .999 * v2[key] + .001 * G[key] ** 2
                P[key] -= lr * (m[key] / (1 - .9 ** t)) / (np.sqrt(v2[key] / (1 - .999 ** t)) + 1e-8)
        if epoch == epochs * 2 // 3:
            lr /= 5
    return dict(kinds=list(K.KINDS), mean=mean.tolist(), scale=scale.tolist(),
                **{key: np.round(np.asarray(val, np.float64), 4).tolist() for key, val in P.items()})


def main():
    print("Gathering training boards…", flush=True)
    X, y, _ = gather(TRAIN)
    print(f"  {len(y)} samples:", dict(zip(K.KINDS, np.bincount(y, minlength=len(K.KINDS)).tolist())), flush=True)
    d = fit(X, y)
    print("Gathering dev boards…", flush=True)
    Xd, yd, _ = gather(DEV, sloppy=False)
    model = K.KindModel(dict(d, sure=SURE))
    truth = [K.SHOWN[K.KINDS[t]] for t in yd]
    got = [g for g, _ in model.names(model.probabilities(Xd))]
    named = [(g, t) for g, t in zip(got, truth) if g]
    wrong = sum(g != t for g, t in named)
    d["sure"] = SURE
    OUT.write_text(json.dumps(d, separators=(",", ":")))
    print(f"Wrote {OUT.name}. Dev boxes: {len(named)}/{len(truth)} named, {wrong} of them wrong")


if __name__ == "__main__":
    main()

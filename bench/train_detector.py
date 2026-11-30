"""Train the part detector (boardcheck/parts.onnx): find and name every part.

  real photos   bench/real_boards.py: 554 photos of 134 real boards to learn from,
                76 photos of 38 other boards to check against while designing (dev),
                42 photos of 21 more boards run once at the end (final, bench/detect_eval.py)
  drawn boards  bench/synth.py seeds 3000..3099, four photos each and once more held
                small in a busy photo (a paper bag, a tiled floor, a hand, a cable), so
                the drawn practice boards are found and clutter is not taken for parts

The network is small (CenterNet-style): for every 4x4 patch of the board it
scores each kind of part and predicts the size of a part centred there. Every
batch is cut at a random place and scale from the photos, turned, flipped,
recoloured, blurred and compressed, so it learns parts and not one board.
It is exported to ONNX and run by the app through OpenCV (boardcheck/detect.py).
The score a spot needs to count as a part (parts.json "sure", 0.25) was chosen on
the dev boards: it boxes more real parts than 0.3 and names them as well.

    python -m venv .venv-train && .venv-train/bin/pip install -r requirements-train.txt
    python -m bench.get_real_boards
    .venv-train/bin/python -m bench.train_detector          # about 35 minutes on an M2 Pro
"""
from __future__ import annotations

import argparse
import json
import math
import random
import time
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from bench import real_boards as R
from bench import synth
from bench.detect_eval import SYN_MAP, report, score_photo
from boardcheck import detect as D

OUT = Path(__file__).with_name("out") / "detector"
SYN_SEEDS = range(3000, 3100)
CROP = 512
C = len(D.CLASSES)


# ---------------------------------------------------------------- data

def _synth_photos(seed):
    """Five photos of one drawn board, long side 640: four filling the frame, one in clutter."""
    b = synth.make_board(seed)
    img = synth.render(b)
    shots = [synth.capture(img, synth.LEVELS[level], seed * 11 + i)
             for i, level in enumerate(("easy", "line", "harsh", "redraw"))]
    rows = []
    for i, (ph, M) in enumerate(shots + [synth.in_clutter(img, seed * 7 + 5)]):
        s = D.SIZE / max(ph.shape[:2])
        ph = cv2.resize(ph, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        path = OUT / "synth" / f"{seed}-{i}.jpg"
        cv2.imwrite(str(path), ph, [cv2.IMWRITE_JPEG_QUALITY, 92])
        boxes = [[v * s for v in synth.moved(p.box, M)] for p in b.parts]
        rows.append((str(path), boxes, [SYN_MAP[p.kind] for p in b.parts]))
    return rows


def synth_set():
    (OUT / "synth").mkdir(parents=True, exist_ok=True)
    index = OUT / "synth" / "index.json"
    if index.exists():
        return json.loads(index.read_text())
    with ProcessPoolExecutor() as pool:
        rows = [r for rs in pool.map(_synth_photos, SYN_SEEDS) for r in rs]
    index.write_text(json.dumps(rows))
    return rows


def real_set(paths):
    rows = []
    for p in paths:
        _, truth = R.photo(p)
        rows.append((str(p), [list(b) for b, _ in truth], [k for _, k in truth]))
    return rows


def _gaussian_radius(h, w, min_overlap=.7):
    """CenterNet's radius: how far a centre may move and still overlap the box by min_overlap."""
    b1, c1 = h + w, w * h * (1 - min_overlap) / (1 + min_overlap)
    r1 = (b1 + math.sqrt(b1 ** 2 - 4 * c1)) / 2
    b2, c2 = 2 * (h + w), (1 - min_overlap) * w * h
    r2 = (b2 + math.sqrt(b2 ** 2 - 16 * c2)) / 2
    b3, c3 = -2 * min_overlap * (h + w), (min_overlap - 1) * w * h
    r3 = (b3 + math.sqrt(b3 ** 2 - 16 * min_overlap * c3)) / 2
    return min(r1, r2, r3)


def _splat(heat, cx, cy, r):
    d = 2 * r + 1
    sigma = d / 6
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    g = np.exp(-(x * x + y * y) / (2 * sigma * sigma))
    H, W = heat.shape
    l, ri, t, b = min(cx, r), min(W - cx, r + 1), min(cy, r), min(H - cy, r + 1)
    np.maximum(heat[cy - t:cy + b, cx - l:cx + ri], g[r - t:r + b, r - l:r + ri], out=heat[cy - t:cy + b, cx - l:cx + ri])


class Boards(torch.utils.data.Dataset):
    """Random cuts of the photos with their targets: score maps, sizes, and where to ignore."""

    def __init__(self, rows, crop=CROP, train=True):
        self.rows, self.crop, self.train = rows, crop, train

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        path, boxes, kinds = self.rows[i]
        r = random.Random()
        img = cv2.imread(path)
        pts = np.array([[[x, y], [x + w, y], [x + w, y + h], [x, y + h]] for x, y, w, h in boxes], np.float32).reshape(-1, 4, 2)
        # scale and stretch, then a random crop (padded with grey when the photo is smaller)
        s = math.exp(r.uniform(math.log(.6), math.log(1.7)))
        a = math.exp(r.uniform(-.2, .2))
        sx, sy = s * a, s / a
        img = cv2.resize(img, None, fx=sx, fy=sy, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
        pts *= (sx, sy)
        H, W = img.shape[:2]
        x0 = r.randint(min(0, W - self.crop), max(0, W - self.crop))
        y0 = r.randint(min(0, H - self.crop), max(0, H - self.crop))
        canvas = np.full((self.crop, self.crop, 3), D.PAD, np.uint8)
        sx0, sy0 = max(0, x0), max(0, y0)
        part = img[sy0:sy0 + self.crop + min(0, y0), sx0:sx0 + self.crop + min(0, x0)]
        canvas[sy0 - y0:sy0 - y0 + part.shape[0], sx0 - x0:sx0 - x0 + part.shape[1]] = part
        img, pts = canvas, pts - (x0, y0)
        # quarter turns and flips: a part looks the same on its side
        k = r.randrange(4)
        for _ in range(k):
            img = np.ascontiguousarray(np.rot90(img))          # counter-clockwise
            pts = np.stack([pts[..., 1], self.crop - pts[..., 0]], -1)
        if r.random() < .5:
            img, pts = img[:, ::-1], np.stack([self.crop - pts[..., 0], pts[..., 1]], -1)
        img = np.ascontiguousarray(img)
        img = self._recolour(img, r)
        heat = np.zeros((C, self.crop // D.STRIDE, self.crop // D.STRIDE), np.float32)
        reg = np.zeros((4,) + heat.shape[1:], np.float32)
        mask = np.zeros(heat.shape[1:], np.float32)
        weight = np.ones(heat.shape[1:], np.float32)
        n = heat.shape[1]
        centres = []
        for p, kind in zip(pts, kinds):
            bx0, by0 = p.min(0)
            bx1, by1 = p.max(0)
            cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
            if not (0 <= cx < self.crop and 0 <= cy < self.crop):
                continue
            w, h = bx1 - bx0, by1 - by0
            if kind is None:  # a label the app does not use: neither a part nor background
                weight[max(0, int(by0 // D.STRIDE)):int(math.ceil(by1 / D.STRIDE)),
                       max(0, int(bx0 // D.STRIDE)):int(math.ceil(bx1 / D.STRIDE))] = 0
                continue
            if kind == "none" or w < 2 or h < 2:
                continue
            gx, gy = cx / D.STRIDE, cy / D.STRIDE
            ix, iy = min(n - 1, int(gx)), min(n - 1, int(gy))
            rad = max(0, int(_gaussian_radius(h / D.STRIDE, w / D.STRIDE)))
            _splat(heat[D.CLASSES.index(kind)], ix, iy, rad)
            reg[:, iy, ix] = (gx - ix, gy - iy, math.log(w), math.log(h))
            mask[iy, ix] = 1
            centres.append((iy, ix))
        for iy, ix in centres:
            weight[iy, ix] = 1
        x = torch.from_numpy(img[..., ::-1].transpose(2, 0, 1).copy()).float() / 255
        return x, torch.from_numpy(heat), torch.from_numpy(reg), torch.from_numpy(mask), torch.from_numpy(weight)

    @staticmethod
    def _recolour(img, r):
        if r.random() < .25:  # boards come green, blue, red, black, white
            img = img[..., r.sample(range(3), 3)].copy()
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 0] = (hsv[..., 0] + r.uniform(-12, 12)) % 180
        hsv[..., 1] *= r.uniform(.6, 1.4)
        hsv[..., 2] *= r.uniform(.6, 1.4)
        img = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR)
        if r.random() < .3:
            img = cv2.GaussianBlur(img, (0, 0), r.uniform(.5, 1.4))
        if r.random() < .3:
            noise = np.random.default_rng(r.randrange(1 << 30)).normal(0, r.uniform(2, 7), img.shape)
            img = np.clip(img + noise, 0, 255).astype(np.uint8)
        if r.random() < .3:
            ok, enc = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, r.randint(35, 90)])
            img = cv2.imdecode(enc, cv2.IMREAD_COLOR)
        return img


# ---------------------------------------------------------------- network

def cbr(i, o, s=1):
    return nn.Sequential(nn.Conv2d(i, o, 3, s, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True))


class Net(nn.Module):
    """A small encoder down to 1/32 and back up to 1/4, with two heads."""

    def __init__(self):
        super().__init__()
        self.d2 = cbr(3, 16, 2)
        self.d4 = nn.Sequential(cbr(16, 32, 2), cbr(32, 32))
        self.d8 = nn.Sequential(cbr(32, 64, 2), cbr(64, 64), cbr(64, 64))
        self.d16 = nn.Sequential(cbr(64, 128, 2), cbr(128, 128), cbr(128, 128))
        self.d32 = nn.Sequential(cbr(128, 192, 2), cbr(192, 192), cbr(192, 192))
        self.l32, self.l16 = nn.Conv2d(192, 96, 1), nn.Conv2d(128, 96, 1)
        self.s16 = cbr(96, 96)
        self.t8, self.l8, self.s8 = nn.Conv2d(96, 64, 1), nn.Conv2d(64, 64, 1), cbr(64, 64)
        self.t4, self.l4, self.s4 = nn.Conv2d(64, 48, 1), nn.Conv2d(32, 48, 1), cbr(48, 48)
        self.heat = nn.Sequential(cbr(48, 48), nn.Conv2d(48, C, 1))
        self.reg = nn.Sequential(cbr(48, 48), nn.Conv2d(48, 4, 1))
        nn.init.constant_(self.heat[-1].bias, -2.19)

    def forward(self, x):
        up = lambda t: F.interpolate(t, scale_factor=2.0, mode="nearest")
        f4 = self.d4(self.d2(x))
        f8 = self.d8(f4)
        f16 = self.d16(f8)
        f32 = self.d32(f16)
        p16 = self.s16(self.l16(f16) + up(self.l32(f32)))
        p8 = self.s8(self.l8(f8) + up(self.t8(p16)))
        p4 = self.s4(self.l4(f4) + up(self.t4(p8)))
        return self.heat(p4), self.reg(p4)


class Exported(nn.Module):
    """What the app runs: scores already squashed to 0..1, then the 4 size maps."""

    def __init__(self, net):
        super().__init__()
        self.net = net

    def forward(self, x):
        h, r = self.net(x)
        return torch.cat([torch.sigmoid(h), r], 1)


def loss_fn(heat_logit, reg, t_heat, t_reg, mask, weight):
    p = torch.sigmoid(heat_logit).clamp(1e-4, 1 - 1e-4)
    pos = t_heat.eq(1).float()
    neg = (1 - pos) * weight[:, None]
    n = pos.sum().clamp(min=1)
    focal = -((torch.log(p) * (1 - p) ** 2 * pos).sum() + (torch.log(1 - p) * p ** 2 * (1 - t_heat) ** 4 * neg).sum()) / n
    m = mask[:, None]
    off = (torch.abs(reg[:, :2] - t_reg[:, :2]) * m).sum() / n
    size = (torch.abs(reg[:, 2:] - t_reg[:, 2:]) * m).sum() / n
    return focal + off + .5 * size, (focal.item(), off.item(), size.item())


# ---------------------------------------------------------------- checking

@torch.no_grad()
def check(net, rows, device, sures=(.2, .3, .4, .5)):
    """Totals per threshold on whole photos, the way the app runs."""
    net.eval()
    tot = {s: Counter() for s in sures}
    for path, boxes, kinds in rows:
        img = cv2.imread(path)
        square, s = D.letterbox(img)
        x = torch.from_numpy(square[..., ::-1].transpose(2, 0, 1).copy()).float()[None].to(device) / 255
        h, r = net(x)
        out = torch.cat([torch.sigmoid(h), r], 1)[0].cpu().numpy()
        truth = list(zip([tuple(b) for b in boxes], kinds))
        for sure in sures:
            dets = [((x0 / s, y0 / s, w / s, h_ / s), D.SHOWN[D.CLASSES[c]], sc)
                    for x0, y0, w, h_, c, sc in D.decode(out, sure)]
            tot[sure] += score_photo(dets, truth)
    net.train()
    return tot


# ---------------------------------------------------------------- training

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=120)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--quick", action="store_true", help="a few batches, to see that it runs")
    args = ap.parse_args()
    torch.manual_seed(0)
    random.seed(0)
    device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    split = R.split()
    real, dev = real_set(split["train"]), real_set(split["dev"])
    syn = synth_set()
    syn_dev = [r for r in syn if int(Path(r[0]).stem.split("-")[0]) >= 3090]
    syn_train = [r for r in syn if r not in syn_dev]
    print(f"{len(real)} real photos, {len(syn_train)} drawn photos to learn from; "
          f"{len(dev)} real and {len(syn_dev)} drawn to check against", flush=True)
    # each epoch: 2 cuts per real photo on average, and a quarter of all cuts from drawn
    # photos, the busy ones (named "-4") twice as often as the others
    rows = real + syn_train
    busy = [Path(r[0]).stem.endswith("-4") for r in syn_train]
    unit = len(real) / 3 / (len(syn_train) + sum(busy))
    weights = [1.0] * len(real) + [unit * (2 if b else 1) for b in busy]
    per_epoch = int(len(real) * 2 * 4 / 3)
    sampler = torch.utils.data.WeightedRandomSampler(weights, per_epoch, replacement=True)
    loader = torch.utils.data.DataLoader(Boards(rows), batch_size=args.batch, sampler=sampler,
                                         num_workers=args.workers, persistent_workers=args.workers > 0,
                                         drop_last=True)
    net = Net().to(device)
    print(f"{sum(p.numel() for p in net.parameters()) / 1e6:.2f}M weights on {device}", flush=True)
    opt = torch.optim.AdamW(net.parameters(), lr=args.lr, weight_decay=1e-4)
    epochs = 1 if args.quick else args.epochs
    steps = epochs * len(loader)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, args.lr, total_steps=steps, pct_start=.05)
    t0, best = time.time(), None
    for epoch in range(epochs):
        run = np.zeros(4)
        for i, (x, th, tr, m, w) in enumerate(loader):
            x, th, tr, m, w = (v.to(device) for v in (x, th, tr, m, w))
            h, r = net(x)
            loss, parts = loss_fn(h, r, th, tr, m, w)
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            run += (loss.item(), *parts)
            if args.quick and i == 5:
                break
        print(f"epoch {epoch + 1}/{epochs}  loss {run[0] / (i + 1):.3f} (score {run[1] / (i + 1):.3f}, "
              f"centre {run[2] / (i + 1):.3f}, size {run[3] / (i + 1):.3f})  {time.time() - t0:.0f}s", flush=True)
        if (epoch + 1) % 20 == 0 or epoch + 1 == epochs:
            tot = check(net, dev, device)
            for sure, t in tot.items():
                print(f"   dev real, sure {sure}: {report(t)}", flush=True)
            print(f"   dev drawn, sure .3: {report(check(net, syn_dev, device, (.3,))[.3])}", flush=True)
            torch.save(net.state_dict(), OUT / "net.pt")
    export(net.cpu())


def export(net, sure=None):
    """Write boardcheck/parts.onnx and parts.json, and check OpenCV gives what PyTorch gives."""
    net.eval()
    model = Exported(net).eval()  # the exporter puts back the mode it found
    x = torch.rand(1, 3, D.SIZE, D.SIZE)
    torch.onnx.export(model, x, str(D.MODEL), input_names=["image"], output_names=["parts"],
                      opset_version=17, dynamo=False)
    info = json.loads(D.INFO.read_text()) if D.INFO.exists() else {}
    info.update(classes=list(D.CLASSES), sure=sure if sure is not None else info.get("sure", .25),
                trained_on="bench/train_detector.py; real photos: Roboflow 100 printed-circuit-board (CC BY 4.0)")
    D.INFO.write_text(json.dumps(info, indent=1) + "\n")
    with torch.no_grad():
        want = model(x)[0].numpy()
    cv = cv2.dnn.readNetFromONNX(str(D.MODEL))
    cv.setInput(x.numpy())
    got = cv.forward()[0]
    print(f"Wrote {D.MODEL.name} ({D.MODEL.stat().st_size / 1e6:.1f} MB); OpenCV vs PyTorch: "
          f"largest difference {np.abs(got - want).max():.2e}", flush=True)


if __name__ == "__main__":
    main()

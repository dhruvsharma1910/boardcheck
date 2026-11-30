# Research

What was looked at before choosing, what was compared, and what was rejected.
Sources marked † were read for this project (November 2026). Others are named
from general knowledge and were not re-read.

## The question

One photo of a good board, boxes named by the user, then photos of the same
board from a fixed camera. The board at the demo is unseen, so whatever decides
"missing" has to work from **one example of that board, with no training on it**.

That splits the job in two, and they were researched separately:

1. **The check** (is each named part still there?). It cannot be trained on the
   demo board, so it compares each photo with the one good photo. Most of this
   document is about that.
2. **Help with naming** (where are the parts, and what kind is each?). This can
   be learned from other boards, because a resistor looks like a resistor on any
   board. See [Finding and naming parts](#finding-and-naming-parts).

## Existing tools and papers

| Source | What it does | Why it is or is not the answer |
|---|---|---|
| [rolandwa/aoi](https://github.com/rolandwa/aoi) † | DIY inspection of assembled boards: golden sample, alignment, optional YOLO and OCR, reads Gerber and BOM. GPL-3.0, 6 commits. | Closest in spirit. Confirms the golden-sample idea. It wants design files a shop-floor user will not have. No code used. |
| [PCB-Fire, arXiv 2102.10777](https://arxiv.org/abs/2102.10777) † (abstract) | Missing-component detection with "pixel theory and object detection". | A trained detector only knows the parts it was trained on. |
| [PatchCore, arXiv 2106.08265](https://arxiv.org/abs/2106.08265) † (abstract) | Memory bank of features from good images; up to 99.6% image AUROC on MVTec AD. | Built for a set of good images. We have one. Finds "something odd", not "which named part". |
| [AnomalyDINO, arXiv 2405.14529](https://arxiv.org/abs/2405.14529) † (abstract) | DINOv2 patch features, no training, one good image. One-shot MVTec AD AUROC 93.1% to 96.6%. | The strongest candidate that was **not** tested. See below. |
| [anomalib](https://github.com/open-edge-platform/anomalib) † | Apache-2.0 library of anomaly methods, PatchCore included. | Heavy for this job, same limits as PatchCore. |
| Commercial AOI machines | Golden board plus per-part windows drawn by an engineer. | The workflow the brief describes. The app copies it: one reference, one window per part. |

## Data sources

| Source | Content | Used? |
|---|---|---|
| [VisA](https://github.com/amazon-science/spot-diff) † | 4 PCB types, about 1,000 good and 100 bad photos each, missing parts among the defects. Data CC BY 4.0. | Best public fit. **Not downloaded** for this project. First thing to add. |
| [Roboflow 100 "printed-circuit-board"](https://universe.roboflow.com/roboflow-100/printed-circuit-board) † | 672 photos of 193 real boards, counted by name (Arduino Mega, Raspberry Pi 3B, Arty, Zedboard and many unnamed ones), every part boxed and labelled by people: 34 labels, and some boards only partly labelled. CC BY 4.0. | **Yes, to find and name parts** ([bench/get_real_boards.py](bench/get_real_boards.py), downloaded with my approval on 29 November). It has no photos of boards with parts missing, so for the check it is only used with parts painted out ([bench/real_check.py](bench/real_check.py)). |
| [PCB-DSLR](https://cvl.tuwien.ac.at/research/cvl-databases/pcb-dslr-dataset/) † | 748 photos of 165 boards, boxes for ICs only. Non-commercial research use. | No. No missing parts, small parts not labelled. |
| [DeepPCB](https://github.com/tangsanli5201/DeepPCB) † | 1,500 template/test pairs: opens, shorts, mouse bites. | No. Trace defects, not parts. |
| Own generator, [bench/synth.py](bench/synth.py) | Boards drawn from a seed in 7 colours and 13 part types. Any part can be left off, with its pads or wiped clean. A camera model adds shift, tilt, uneven light, shadow, glare, blur, noise, JPEG, and the drift of an AI image editor. | **Yes.** The answer is known exactly, so every claim below is measured. |

**The honest gap:** no photo of a real board with a part really removed has been
tested. The check is measured on drawn boards, and on real photos with parts
painted out (below). Finding and naming parts is measured on real photos of 21
boards it never learned from. Nothing has been measured on real AI-edited images.

## Options compared

Same boxes, same photos, thresholds set on the training boards only. Details,
and the result by part type and board colour, in [bench/RESULTS.md](bench/RESULTS.md).

| Method | AUC | Missed | False alarms | Photos fully right | easy | line | redraw | harsh |
|---|---|---|---|---|---|---|---|---|
| Pixel difference, as taken | 0.8181 | 92 of 602 | 2902 of 7014 | 20.4% | 78% | 1% | 3% | 0% |
| Pixel difference, aligned | 0.9628 | 34 of 602 | 1053 of 7014 | 49.8% | 93% | 63% | 41% | 2% |
| SSIM, aligned | 0.9965 | 6 of 602 | 395 of 7014 | 69.4% | 98% | 97% | 35% | 48% |
| Template match (NCC), aligned | 0.9990 | 7 of 602 | 94 of 7014 | 82.9% | 100% | 97% | 61% | 74% |
| This app without alignment | 0.9795 | 29 of 602 | 844 of 7014 | 64.6% | 98% | 72% | 88% | 1% |
| This app plus light matching (dropped) | 0.9999 | 8 of 602 | 7 of 7014 | 97.3% | 100% | 100% | 98% | 91% |
| This app without the bare-board vote | 1.0000 | 4 of 602 | 3 of 7014 | 98.8% | 100% | 100% | 99% | 96% |
| This app | 1.0000 | 8 of 602 | 2 of 7014 | 98.1% | 100% | 100% | 98% | 94% |

The app's shipped three-way verdict on the same 480 unseen photos:

| | said present | said check by eye | said missing |
|---|---|---|---|
| really present | 6983 | 30 | 1 |
| really missing | 1 | 21 | 580 |

Two results that do not flatter the design: on the final boards the app scored slightly
better *without* the bare-board vote (98.8% against 98.1% of photos), although on the
development boards it was the other way round (97.8% against 98.1%). The final set was run
once, so nothing was changed because of it. And 8 of the 10 two-way errors are black
chips on black boards, which is the known weak spot.

### Black parts on black boards

A second practice set was drawn only for this: 40 black boards (2000 to 2039), 320
photos, 5,208 part checks, 377 missing ([bench/dark_boards.py](bench/dark_boards.py)).
The app as shipped gives 1 wrong answer. It sends 82 parts (1.6%) to check by eye, 49
of them really missing. 52 of the 82 are in redrawn photos.

Many of the missing small parts score as "not bare board". A black body on a black board
cannot vote, so only the silver pads do, and pads stay when a part goes. Letting
only the middle of each box vote ([bench/core_vote.patch](bench/core_vote.patch)),
refitted on the same training boards, gives:

| | Black boards: wrong | Black boards: check by eye | Development photos fully right |
|---|---|---|---|
| As shipped | 1 | 82 | 98.1% |
| Only the middle votes | 0 | 85 | 98.4% |

That is one answer, three checks and one photo, too little to replace a method
that was already frozen and scored on the final boards. It was not adopted.

### The same check on photos of real boards

The method was fitted on drawn boards only, so the open question was whether real
board texture sets it off. Each real photo was checked against itself photographed
again by the same camera model, once complete and once with one to three named
parts painted out ([bench/real_check.py](bench/real_check.py), results in
[bench/RESULTS-real.md](bench/RESULTS-real.md)). On 38 photos of 19 boards held
back and run once:

| Capture change | Parts in place called missing | sent to check by eye | Painted-out parts called missing | sent to check by eye | called in place |
|---|---|---|---|---|---|
| easy | 0 of 811 | 0 | 79 of 79 | 0 | 0 |
| line | 0 of 811 | 0 | 79 of 79 | 0 | 0 |
| harsh | 2 of 811 | 43 | 75 of 79 | 4 | 0 |

No photo was refused, so alignment held on all of them. Nothing in the app was
changed after the development run (76 photos of 38 other boards: 7 false alarms in
1,607, all under `harsh`). The limit of this test: a painted-out part is smoother
than a real empty footprint, which keeps its pads, so the "called missing" columns
flatter the app. The false-alarm columns do not depend on the painting.

## Finding and naming parts

Naming every part by hand is the slow step, so the app offers boxes and names. Three
ways were built and measured, in this order
([bench/detect_eval.py](bench/detect_eval.py), final boards, run once):

| Way | Real boards: parts 16 px and up that got a box | named right | Drawn boards: boxed | named right |
|---|---|---|---|---|
| Boxes from colour and edges (`suggest.find_parts`), no names | 16% | – | 67% | – |
| The same boxes, named by a small classifier trained on drawn boards (removed) | 16% | not measured; on my own board photo it left the parts as "Part n" | 67% | 99% of the boxed parts |
| One network that finds and names, trained on real photos and drawn boards (`detect.py`) | **71%** | **78%** | **98%** | **98%** |

The second row is the lesson of this project: a model that scores 99% on drawings
can be useless on photographs. It was replaced after it was tried on a real board.

The network that replaced it follows the CenterNet idea
([Objects as Points, arXiv 1904.07850](https://arxiv.org/abs/1904.07850)): for each
spot on the board it scores each kind of part and predicts the size of a part centred
there, trained with focal loss ([arXiv 1708.02002](https://arxiv.org/abs/1708.02002)).
It has 1.6 million weights, trains in about 35 minutes on a laptop, and is exported
to ONNX so the app runs it through OpenCV with no deep-learning library installed.
The photos are from Roboflow 100
([arXiv 2211.13523](https://arxiv.org/abs/2211.13523), and the data-source table
above). Boards were split by name, so no board is on both sides of the test.

Not tried: a ready-made detector such as Ultralytics YOLO, so no claim is made about
which would find more parts. The small network was written by hand so that training
needs only PyTorch, the app needs only OpenCV, and every step can be explained.

The limits are in the README: parts under about 10 px are mostly missed, two thirds
of the wrong names are a resistor and a capacitor mixed up, and the labels of the
photo set are incomplete.

## What was picked and why

**For the check:** align, measure each named part, judge the difference against the
photo's own noise, decide with a 7-weight model. It beats the simple methods where
they break (light, redrawn texture), runs on a CPU, and can say why.

**For naming:** the trained network above proposes boxes and names. The user keeps
the last word, and the check never uses the names, so a wrong name cannot cause a
wrong verdict.

## What was tried and dropped, or rejected

- **Pixel difference.** Useless without alignment, and alarmed by any change of light even with it.
- **SSIM.** Good until texture changes: an AI redraw sets it off everywhere.
- **Template matching.** The best simple method and the real competitor. It cannot tell "printed text changed" from "part gone".
- **Global light matching.** Built, measured, removed. It looked essential and made results worse once each part was corrected by the ring of board around it. The code stays in [bench/dropped_light.py](bench/dropped_light.py) so the row above can be reproduced.
- **Raw differences as features.** Replaced by ratios to a noise floor: a difference of 0.12 is damning in a clean photo and ordinary in a blurred one.
- **A trained detector as the checker** (find the parts in every photo and report the ones not found). It would need labelled photos of this board with parts present and missing. There are none, and the demo board is unseen. A trained detector is used only to propose boxes and names (above); it misses 29% of the larger parts on real boards, and as the checker each miss would be a false alarm.
- **Asking a vision language model.** Not allowed (offline), and not repeatable.

## Not tested: DINOv2

AnomalyDINO suggests DINOv2 features would cope well with redrawn textures. Its
weights were not downloaded for this project, so no claim is made about
which is better. The benchmark is built so that it can be added as one more
column: score each box in `bench/dataset.py` and refit.

## How the numbers were kept honest

- Boards are split by seed: 100 to 139 fit the weights, 500 to 539 were looked at while designing, 900 to 959 were run once after the design was frozen.
- The `harsh` light level is never used for fitting.
- Boxes are drawn sloppily on purpose, and only some parts are named, as a person would.
- Boards 2000 to 2039 are practice only, drawn after the final run to study black boards. Nothing in the app was changed because of them.
- Before the freeze, a first version of the benchmark had no separate final set. Its test boards had been looked at, so they were demoted to development boards.

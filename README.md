# BoardCheck: which part is missing?

Task B. Upload one photo of a good circuit board, name its parts once, then drop
in photos of the same board. Each photo comes back as **OK** in green, or with the
missing parts named and marked. Runs entirely on your own laptop.

![A checked photo with three missing parts named and crossed out](docs/missing.jpg)

| Naming parts | A complete board |
|---|---|
| ![Naming parts on the good board](docs/naming.jpg) | ![OK in green](docs/ok.jpg) |

## Install and run

You need Python 3.12 or newer. The first run needs internet once, to install
packages. After that it works with the network off.

Mac or Linux:

```bash
./run.sh
```

Windows: double-click `run.bat`.

The page opens at <http://127.0.0.1:8321>. Keep the terminal window open while you
use it. If macOS asks whether Terminal may read the folder, allow it.

By hand, if you prefer:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python -m boardcheck
```

No internet at all on that computer? Build a zip that carries its packages, on a
computer of the same kind that does have internet, and copy it across. `run.sh` or
`run.bat` inside it then installs with the network off (Python 3.12 or 3.13):

```bash
python3 tools/bundle.py
```

## Use it

1. **Good board.** Drop in a photo with every part fitted. Or click *Try the sample board*, or one of the five *practice boards* whose parts are already named.
2. **Name parts.** Press **Find all parts**: a small network trained on photos of real boards boxes every part it can see and names each one by its kind (Resistor 1, Capacitor 2, Chip 3, Connector 4, LED 5 and so on). The names are guesses: rename any you like, and remove any box that isn't a part. Or click a part: you get the network's box and name for it, or, where it found nothing, a box drawn from the edges around your click. Or drag a box yourself; it gets the name of the part it covers. Boxes move and resize, names are saved as you go.
   **Label pins.** Select the box around a connector and press *Label pins*. Pick the board
   and the connector, and the corner pin 1 is in. The box is split into pins, each named by
   what it means (`D13 = SPI SCK, built-in LED`), so a missing or bent pin is reported by
   name. Built in: Arduino Uno R3, ESP32-DevKitC V4, Basys 3, PYNQ-Z2, Boolean Board and the Intel 8085 CPU chip, with the pin tables copied from the makers' documents (each
   file in `boardcheck/pinouts/` names its sources). For any other board, choose *Other: teach
   a new board*: describe its connectors once and it is saved on this computer. Where a
   maker's documents disagree (Boolean Board) or leave pin 1 unstated (ESP32-DevKitC), the
   board's note in the panel says so. Pin-by-pin checking was measured on drawn headers only.
3. **Check photos.** Drop in one photo or many.

| Result | Meaning |
|---|---|
| **OK** (green) | Every named part is in place. |
| **MISSING** (red) | The named parts are gone. Each is crossed out on the photo. |
| **CHECK BY EYE** (amber) | The app is not certain. It shows both crops and you decide. |
| **CAN'T CHECK** (grey) | The photo does not line up with the good board. |

Each practice board comes with six photos (*Use the 6 practice photos*): complete, one part
missing, three missing, the same in harsh light, and a different board that should come
back CAN'T CHECK. They are also in `samples/boards/` to drag in by hand.

Photos can be JPG, PNG, WebP or iPhone HEIC. They may differ a little in position,
light and size. Good practice: same camera, whole board in frame, in focus.

## How well it works

On 480 test photos of 60 boards never used for tuning, under four kinds of camera and light drift:

- **436** photos (90.8%) were answered exactly right.
- **42** (8.8%) were right but asked the operator to look at one or more parts.
- **2** (0.4%) contained a wrong answer: one missing part called present, one present part called missing.

Each photo takes about 0.4 seconds on an M2 Pro.

**Find all parts** is a small network (1.6 million weights, [boardcheck/detect.py](boardcheck/detect.py))
trained on 554 photos of 134 real boards, every part boxed and labelled by people (see
[Credits](#credits)), and on drawn boards. It looks at the whole photo, then zooms in on
the area where it found parts. On 21 real boards it never learned from and 60 drawn test
boards, run once (`python -m bench.detect_eval final`):

| | Real boards: parts 16 px and up that got a box | named right | Drawn boards: parts that got a box | named right |
|---|---|---|---|---|
| Previous finder (boxes from colour; names came from a second model) | 16% | – | 67% | – |
| Trained network | **71%** | **78%** | **98%** | **98%** |

- **Small parts.** The network sees the board at 640 pixels across. Most labelled parts
  in these photos are resistors and capacitors under 10 pixels at that size; counting
  them, 38% of all real parts got a box.
- **Wrong names.** Two thirds of the wrong names are a tiny resistor called a capacitor or
  the other way round. Next: a chip called a transistor and the other way round.
- **Boxes on no part.** The labels are incomplete: some boards have only some parts
  labelled. 59% of the boxes touch no label at all. The AI looked at 60 of those, picked
  at random: about 50 were on a part the labellers had skipped, 4 were not parts (a
  printed logo, bare pads), and 6 it could not tell. So roughly 9 boxes in 10 are on a
  part: an estimate from that sample, not a measurement.
- **Board held small in a busy photo** (drawn boards over a paper bag, a tiled floor, a
  hand, a cable): 89% of parts boxed, 96% named right, 7% of boxes on no part.
- **Time:** 33 ms for a 12-megapixel photo on an M2 Pro.
- **Not covered:** parts the labels have too few of to learn (displays, fuses,
  potentiometers, batteries, buzzers). A box on one of those gets the nearest kind it
  knows, or no box.

Names are only labels: the missing-part check compares each box with the good photo and
does not use them. An earlier namer trained only on drawn boards scored 99% on drawings
and left real boards as Part n; it was replaced.

The missing-part check itself is measured on drawn boards only: the real photo set has no
boards with parts missing. See [RESEARCH.md](RESEARCH.md) for the comparison and its limits.

## More

- [ARCHITECTURE.md](ARCHITECTURE.md): how it works and the trade-offs
- [RESEARCH.md](RESEARCH.md): what was compared and why this was chosen
- [AI_COLLAB.md](AI_COLLAB.md): how the AI was used; the full chat is in [chat/](chat/)

Run the tests (about 30 seconds). They include a full check with every connection
outside this computer blocked:

```bash
.venv/bin/python -m unittest
```

Every push runs [these checks](.github/workflows/ci.yml): the tests on Linux, macOS and
Windows, a first run on a clean machine of each, and an install and check with the
network cut. The same start-to-finish check on your own machine:

```bash
.venv/bin/python tests/smoke.py
```

Retrain the part finder (about 35 minutes on an M2 Pro; downloads 60 MB of photos and PyTorch):

```bash
python3 -m venv .venv-train && .venv-train/bin/pip install -r requirements-train.txt
.venv-train/bin/python -m bench.get_real_boards && .venv-train/bin/python -m bench.train_detector
.venv/bin/python -m bench.detect_eval dev
```

Repeat the benchmark (about 15 minutes):

```bash
.venv/bin/pip install -r requirements-bench.txt && .venv/bin/python -m bench.dataset train dev test && .venv/bin/python -m bench.fit test
```

## Credits

The real board photos the part finder learned from are Roboflow 100
["printed-circuit-board"](https://universe.roboflow.com/roboflow-100/printed-circuit-board)
(part of [RF100](https://rf100.org)), licensed
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), originally created by T, Pankaj,
Aniket Dhanotia, Tejasvi Singh, Garvita Vijay, Goku, Kavya Shukla, Aniket Choudhary,
Ananya Kharayat, Monika Patel, Pearl Rathour, Devansh Shrivastava, Priyansh Urajput,
Sejal, Roshni Ghai, Krishna Gambhir, Ayush Sahu, Ujjwal Sharma, Divyam Jha, Kanchan,
Kartik Attri, Lav Naruka, Kas and Preeti Sharma. The photos are not in this repository;
`bench/get_real_boards.py` downloads them. Only the network trained on them
(`boardcheck/parts.onnx`) is included.

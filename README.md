# BoardCheck: which part is missing?

Task B. Upload one photo of a good circuit board, name its parts once, then drop
in photos of the same board. Each photo comes back as **OK** in green, or with the
missing parts named and marked. Runs entirely on your own laptop.

![A checked photo: three missing parts named in the banner and crossed out on the board](docs/missing.jpg)

| Naming parts: found and named by the app | A complete board | Dark theme |
|---|---|---|
| ![Naming parts on the good board](docs/naming.jpg) | ![OK in green](docs/ok.jpg) | ![The same screen in the dark theme](docs/dark.jpg) |

**On a photo of a real board** (a ZedBoard, from the photo set in the [Credits](#credits), enlarged from 640 pixels):

| Find all parts: 226 found and named by the app | The same board with three parts painted out of the photo |
|---|---|
| ![Find all parts on a photo of a real board](docs/real-naming.jpg) | ![Three missing parts named and marked on a real board](docs/real-missing.jpg) |

The names are the network's own guesses, mistakes included: it calls the small display a
Chip, one of the push buttons an Inductor, and a barcode sticker a Connector. For the second
picture the photo was photographed again by the test's camera model with three parts
painted out, the one it named Chip 5 and two push buttons
([bench/real_check.py](bench/real_check.py)); the complete photo beside it came back OK.

The other three documents: [ARCHITECTURE.md](ARCHITECTURE.md) (how it works, the
diagram, the trade-offs), [RESEARCH.md](RESEARCH.md) (what was compared and why this
was chosen), [AI_COLLAB.md](AI_COLLAB.md) (how the AI was used). The full AI chat is
in [chat/full-chat.md](chat/full-chat.md).

## Install and run

You need Python 3.12 or newer. The first run needs internet once, to install
packages. After that it works with the network off.

```bash
git clone https://github.com/dhruvsharma1910/boardcheck.git
cd boardcheck
./run.sh
```

On Windows, double-click `run.bat` instead of the last line (or type `.\run.bat`).

The page opens at <http://127.0.0.1:8321>. Keep the terminal window open while you
use it. If macOS asks whether Terminal may read the folder, allow it.

By hand, if you prefer (Mac or Linux):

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

1. **Good board.** Drop in a photo with every part fitted. No photo to hand? Click
   *Try the sample board*, or one of the five *practice boards* whose parts are
   already named.
2. **Name parts.** Three ways, and you can mix them:
   - **Find all parts.** A small network trained on photos of real boards boxes every
     part it can see and names each by its kind (Resistor 1, Capacitor 2, Chip 3,
     Connector 4, LED 5 and so on). The names are guesses: rename any you like, and
     remove any box that isn't a part.
   - **Click a part.** You get the network's box and name for it, or, where it found
     nothing, a box drawn from the edges around your click.
   - **Drag a box** yourself. It gets the name of the part it covers.

   Boxes move and resize, names save as you type, and Ctrl+Z undoes. On a crowded board
   a name is drawn only where it has room; point at any box to see its name.
3. **Check photos.** Drop in one photo or many.

| Result | Meaning |
|---|---|
| **OK** (green) | Every named part is in place. |
| **MISSING** (red) | The named parts are gone. Each is crossed out on the photo. |
| **CHECK BY EYE** (amber) | The app is not certain. It shows both crops and you decide. |
| **CAN'T CHECK** (grey) | The photo does not line up with the good board. |

Click a part in the list to zoom to it and see it beside the good board, with a dial
showing how sure the app is. The left and right arrow keys move between photos. A
reload comes back to the same board and photo. *Save results* writes a CSV of every
photo. If you change the parts after checking photos, the app says so and offers to
check them again. The moon button in the top bar switches between light and dark.

Each practice board comes with six photos (*Use the 6 practice photos*): complete, one part
missing, three missing, the same in harsh light, and a different board that should come
back CAN'T CHECK. They are also in `samples/boards/` to drag in by hand.

Photos can be JPG, PNG, WebP or iPhone HEIC. They may differ a little in position,
light and size. Good practice: same camera, whole board in frame, in focus.

### Label pins

Select the box around a connector and press *Label pins*. Pick the board and the
connector, and the corner pin 1 is in. The box is split into pins, each named by what it
means (`D13 = SPI SCK, built-in LED`), so a missing or bent pin is reported by name.

Built in: Arduino Uno R3, ESP32-DevKitC V4, Basys 3, PYNQ-Z2, Boolean Board and the Intel
8085 CPU chip, with the pin tables copied from the makers' documents (each file in
`boardcheck/pinouts/` names its sources). For any other board, choose *Other: teach a new
board*: describe its connectors once and it is saved on this computer. Where a maker's
documents disagree (Boolean Board) or leave pin 1 unstated (ESP32-DevKitC), the board's
note in the panel says so. Pin-by-pin checking was measured on drawn headers only.

## How well it works

### Checking photos for missing parts

**Drawn boards.** 480 test photos of 60 boards never used for tuning, under four kinds of
camera and light drift ([bench/RESULTS.md](bench/RESULTS.md)):

- **436** photos (90.8%) were answered exactly right.
- **42** (8.8%) were right but asked the operator to look at one or more parts.
- **2** (0.4%) contained a wrong answer: one missing part called present, one present part called missing.

Forced to answer present or missing for every part, with no "check by eye", the same
method gets 98.1% of those photos fully right. That is the figure compared with the
other methods in [RESEARCH.md](RESEARCH.md), where the best simple one scores 82.9%.

**Real boards.** Nobody publishes photos of one real board with and without a part, so
each real photo was checked against itself photographed again (moved, tilted, relit,
blurred, recompressed), once complete and once with one to three named parts painted
out. 38 photos of 19 real boards the app never saw, run once
([bench/RESULTS-real.md](bench/RESULTS-real.md)):

| Capture change | Complete photos shown green OK | Parts in place called missing | Painted-out parts called missing | sent to check by eye | called in place |
|---|---|---|---|---|---|
| Small, or a fixed camera's drift | 38 of 38 | 0 of 811 | 79 of 79 | 0 | 0 |
| Harsh: tilt, shadow, glare, blur | 24 of 38 (the other 14 asked for a look) | 2 of 811 | 75 of 79 | 4 | 0 |

A painted-out part is smoother than a real empty footprint, which keeps its pads, so the
right-hand columns are kinder than real missing parts would be. The left-hand columns
are the fair part: no false alarm on real board texture until the light turns harsh.
Photos of a real board with a part really removed are still untested.

A photo takes about 0.4 seconds with a few dozen parts named and about 1 second with 223
(M2 Pro).

### Finding and naming parts

**Find all parts** is a small network (1.6 million weights, [boardcheck/detect.py](boardcheck/detect.py))
trained on 554 photos of 134 real boards, every part boxed and labelled by people (see
[Credits](#credits)), and on drawn boards. It looks at the whole photo, then zooms in on
the area where it found parts. On 21 real boards it never learned from and 60 drawn test
boards, run once (`python -m bench.detect_eval final`):

| | Real boards: parts 16 px and up that got a box | named right | Drawn boards: parts that got a box | named right |
|---|---|---|---|---|
| Previous finder (boxes from colour, no names) | 16% | – | 67% | – |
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
does not use them. So a wrong name never causes a wrong verdict.

## Tests and CI

Run the tests (about a minute). They include a full check with every connection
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

## Reproduce the numbers

The benchmark on drawn boards (about 15 minutes):

```bash
.venv/bin/pip install -r requirements-bench.txt && .venv/bin/python -m bench.dataset train dev test && .venv/bin/python -m bench.fit test
```

Retrain the part finder (about 35 minutes on an M2 Pro; downloads 60 MB of photos and PyTorch):

```bash
python3 -m venv .venv-train && .venv-train/bin/pip install -r requirements-train.txt
.venv-train/bin/python -m bench.get_real_boards && .venv-train/bin/python -m bench.train_detector
.venv/bin/python -m bench.detect_eval dev
```

The missing-part check on real boards (about 5 minutes, needs the photos from the step above):

```bash
.venv/bin/python -m bench.real_check dev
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
`bench/get_real_boards.py` downloads them. The network trained on them
(`boardcheck/parts.onnx`) is included, and one photo of the set, a ZedBoard, appears in the
two real-board screenshots near the top of this page: enlarged, and in the second with
three parts painted out.

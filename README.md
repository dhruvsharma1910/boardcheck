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
2. **Name parts.** Click a part and a box appears around it; type its name. Or drag a box yourself. Or press **Find all parts**: the app boxes every part it can see and names each one by what it looks like (Resistor 1, Chip 2, LED 3 and so on). A part it is not sure about is called Part 1, Part 2 and so on. The names are guesses: rename any you like, and remove any box that isn't a part. A box you click or drag yourself gets a suggested name the same way. Boxes move and resize, names are saved as you go.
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

**Find all parts**, on 40 drawn boards not used to tune it: 92% of parts got a box and
95% of the boxes were real parts. It is weakest where parts match the board: black parts
on black boards (71%) and white boards (71%, where it often boxes a part's body but not
its metal ends). Naming parts with nothing but its boxes and checking 160 photos gave no
wrong answers; 19 photos asked the operator to look. With the same boards held small in
a busy photo (a paper bag, a tiled floor, a hand, a cable), 3 of 591 boxes landed off the
board, but only 48% of parts were boxed: small parts are then a few pixels across. For
your own reference photo, fill the frame with the board. `python -m bench.find_eval 500 540`
repeats this.

**Naming parts by kind.** Find all parts then names each box with a small neural network
([boardcheck/kinds.py](boardcheck/kinds.py)) trained on 200 drawn boards (`python -m
bench.fit_kinds`). On 60 test boards it never saw, of 3,969 parts that got a box, 99.2%
were named right, 0.1% wrong and 0.7% left as Part n; 22 of 249 boxes that held no part
were given a name anyway. Held small in a busy photo: 96.2% right, 0.2% wrong. `python
-m bench.kind_eval 900 960` repeats this. These numbers mostly show that it learned the
drawings: it has never seen a real board, and real boards have parts the drawings lack
(displays, switches, jacks). Expect more wrong names and more Part n on a real photo. A
name is only a label: the check compares each box with the good photo and does not use
it.

All of this was measured on drawn boards, not real photographs. See
[RESEARCH.md](RESEARCH.md) for the comparison and its limits.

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

Repeat the benchmark (about 15 minutes):

```bash
.venv/bin/pip install -r requirements-bench.txt && .venv/bin/python -m bench.dataset train dev test && .venv/bin/python -m bench.fit test
```

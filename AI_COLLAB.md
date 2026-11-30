# How I worked with the AI

I built this with Claude Code. The AI wrote the code, the tests, the benchmark and
the documents. That includes this file, which I asked it to write from the chat
record. I set the limits, chose between the options it gave me, and pushed back when
the result was not good enough. The full chat, from my first prompt, is in
[chat/full-chat.md](chat/full-chat.md), and every decision and quote below can be
found there.

How to read the "Why" lines: where I typed a reason, it is quoted. Where I only
picked one of the options the AI offered, the text of that option is quoted and
marked as such. Nothing here was reworded to sound better than the chat.

## How we reached a shared understanding

1. **Before any code.** The AI read the brief and asked me four questions at once:
   what it could download, how to choose the detector, what a close call should
   look like, and how parts are pointed out. Each question came with options and
   one recommendation. My answers are [excerpt #1](#chat-excerpt-1).
2. **After the first build.** It reported what worked and what didn't, including a
   conflict between two of my answers: I asked for a benchmark against a neural
   model but did not allow the model to be downloaded. It also named its own weak
   spots, and asked again for Archify, which the brief requires. I approved it.
3. **Next day.** I moved the project to this GitHub account and asked for testing
   with CI/CD (decision 5).
4. **Getting ready for the demo.** I asked for demo boards I would not have to name,
   then for a saved list of real boards. The AI explained why a list could not place
   parts on my own photos and asked how to solve the naming instead. When I asked for
   the meaning of each pin, it asked what that should do in the app, and I added that
   I must be able to teach it new boards. See [excerpt #2](#chat-excerpt-2).
5. **Making it learn.** I asked why the app could not learn to recognise the parts
   itself, since I was doing the naming. When its first answer still named parts
   "Part n", the AI tested on real labelled photos for the first time, found that
   finding the parts was the bigger problem, and asked before each download. See
   [excerpt #3](#chat-excerpt-3).
6. **A review before submitting.** I asked for a proper review of the whole project
   against the brief and for a fancier UI (decision 10).
7. **Every result** came back with what had not been checked. The biggest open risk
   is stated the same way throughout: no photo of a real board with a part really
   removed has been tested.

## Ten key decisions

## Decision 1: what may be downloaded
AI suggested: four downloads: Python packages (~150 MB), the Archify diagram tool, DINOv2-small weights (~85 MB), and real board photos (the VisA set, a 1.8 GB file)
I decided: Python packages only. Later I approved Archify, which the brief requires, and in decision 9 a smaller photo set and PyTorch for training. DINOv2 and the VisA photos were never downloaded
Why: the chat records the choice but no reason for it
Evidence: chat excerpt #1. It shaped everything after: the practice boards are drawn by our own code ([bench/synth.py](bench/synth.py)), and DINOv2 is listed in [RESEARCH.md](RESEARCH.md) as "not tested" instead of being given a score

## Decision 2: how to choose the detection method
AI suggested: three ways: benchmark first, classical only, or neural from the start. It recommended the benchmark
I decided: benchmark, then choose
Why: the option I picked said "Build a classical pipeline (align, normalise light, compare each part), test it against DINOv2 features on the same data, and keep whichever wins."
Evidence: chat excerpt #1 and [bench/RESULTS.md](bench/RESULTS.md), 480 photos of 60 boards never used for tuning. Photos fully right: this app 98.1%, template matching 82.9%, SSIM 69.4%, aligned pixel difference 49.8%, raw pixel difference 20.4%. Because of decision 1 the comparison has no DINOv2 column, and the AI said so in its first report: "without the DINOv2 weights I could only compare classical methods" (full chat, 24 November)

## Decision 3: what a close call looks like
AI suggested: a third "check by eye" state, or always decide, or lean towards missing. It recommended the third state
I decided: the third state
Why: the option I picked said "Verdict is OK, MISSING, or an amber 'check by eye' on that one part. Honest, but slightly more than the brief asks for."
Evidence: chat excerpt #1 and the same 480 photos. Forced to answer present or missing, 9 photos contained a wrong answer. With the third state, 2 do: one missing part called present, one present part called missing. 51 of 7,616 part checks go to the operator, 21 really missing and 30 really present

## Decision 4: how the user points out a part
AI suggested: click or drag, drag only, or detect every part automatically. It recommended click or drag
I decided: click or drag
Why: the option I picked said "One click proposes a box around the part under the cursor; dragging draws your own. Boxes can be moved and resized." Auto-detect was described as "messy on unseen boards", and the demo board is unseen
Evidence: chat excerpt #1. In the tests, a click that draws its box from the edges around it gives a good box (overlap above 0.6) for 103 of 120 parts. Since decision 9 a click asks the trained part finder first and falls back to those edges; anything else is dragged

## Decision 5: test it on clean machines, with CI
AI suggested: nothing until I asked. Its report the day before said "I haven't tested a clean install or Windows."
I decided: testing with CI/CD, on a new repo under this account. The AI proposed what CI should prove and I kept all of it: tests on Linux, macOS and Windows with Python 3.12 and 3.13, a first run on a clean machine of each, an install and check with the network cut, and a zip per system that installs with no internet
Why: in my own words, "… BUILD UP THIS PROJECT BY FRIDAY EVENING BY TESTING- WITH CI/CD AND OTHER THINGS TO SHOW THAT WE ARE MAKING GRADUAL PROGRESS AS THE GITHUB COMMITS WILL BE MONITORED"
Evidence: full chat, 25 November, and [.github/workflows/](.github/workflows/). All 10 CI jobs pass on every push. Setting it up also found a real bug: on a Mac with only an older Python, `run.sh` failed with a confusing pip error. It now says what is needed

## Decision 6: a saved list of real boards, or let the app find the parts
AI suggested: I asked for a database of boards like Arduino, ESP32, 8085 kits, PYNQ and Basys, so I would not have to name parts. The AI said a list cannot place parts on my own photo, because the positions change with every photo and between versions and clones, and made-up positions would give wrong answers. It offered a "Find all parts" button, drawn look-alike boards, or both, and recommended the button
I decided: the button
Why: the option I picked said "A 'Find all parts' button. On a photo of any real board it boxes every part and names each one (Chip 1, Connector 2, Part 3…). You delete the wrong boxes instead of typing names. Not tested on real photos yet."
Evidence: chat excerpt #2. On 40 drawn development boards, 92% of parts got a box and 95% of the boxes were real parts ([bench/find_eval.py](bench/find_eval.py)). It did not survive real photos: my first one, a board held in my hand, got boxes off the board, and on real labelled photos it boxed only 16% of the larger parts (decision 9). For my demo the AI also added five practice boards with their parts already named ([samples/boards](samples/boards)); their 30 photos give no wrong answers

## Decision 7: what knowing each pin's meaning should do
AI suggested: three options: label pins on the photo, a pin reference panel only, or name whole parts by fitting a saved layout to my photo. It recommended labelling, said the pin tables would come from the makers' own documents and not from memory, and that none of this helps with an unseen interview board
I decided: label pins on the photo, and let me teach it new boards
Why: the option I picked said "Box a header once and pick which one it is (e.g. 'Arduino digital 0-7', 'Basys 3 Pmod JA'). The app splits the box into pins and labels each one (D0, D1…; JA1 = FPGA pin J1). A missing or bent pin is then reported by its meaning." In my own words: "Let other be the optoin to choose those predetermined boards and allow us to teach it new boards for the interview"
Evidence: chat excerpt #2, [boardcheck/pinouts.py](boardcheck/pinouts.py) and the built-in tables in [boardcheck/pinouts/](boardcheck/pinouts/), each naming the documents it was copied from. Measured on 27 November on 23 drawn boards with a header split into pins: no false alarms on complete photos, every pin flagged when the header was gone, and one painted-out pin named in all 23 with no other pin flagged. [tests/test_engine.py](tests/test_engine.py), class `Pins`, repeats the one-pin case on 3 boards at every push. Bent pins on real boards are untested

## Decision 8: let the app learn what each kind of part looks like
AI suggested: when I asked why the model could not be trained to identify the parts itself, the AI said the checking is already learned, but that naming a part needs a model shown many labelled photos of it, and we had none of real boards. It offered to train a recogniser of part kinds on the drawn boards, or to finish a menu of part names. It recommended training, and warned that a recogniser learned from drawings would sometimes be wrong on a real board
I decided: train part types
Why: in my own words, "but why can't we train the model to identify the parts regardless of the camera angle" and "how is this supposed to be an ai model if i am only doing all the work"
Evidence: chat excerpt #3. A small network trained on 200 drawn boards (`boardcheck/kinds.py`, now removed; in the history at commit b683ca9). On 60 drawn test boards it named 99.2% of the boxed parts right. On my real board it still named parts "Part n", which led to decision 9. The lesson, a model that scores 99% on drawings and fails on photographs, is in [RESEARCH.md](RESEARCH.md)

## Decision 9: learn from photos of real boards
AI suggested: after I said it still named parts "Part n", the AI asked to download a free set of 672 real board photos with every part labelled by people (Roboflow 100 "printed-circuit-board", CC BY 4.0, 60 MB), keeping the photos out of the repo. On them it found that Find all parts itself was the bigger problem: only 11% of its boxes were on a real part. It then asked to install PyTorch (about 165 MB, for training only) to train a network that finds and names the parts in one go, run by the app through OpenCV so the laptop install does not change. It recommended both
I decided: yes to both
Why: in my own words, "It is still not good enough" and "still naming it parts instead of the actual name of that part- is this the best you can do". The options I picked said "I retrain the part namer on real photos, test it on real boards it never saw, and report the numbers honestly." and "Train a real-photo part detector, test it on 21 real boards it never saw, and wire it into Find all parts, click and drag."
Evidence: chat excerpt #3. [boardcheck/detect.py](boardcheck/detect.py) runs [boardcheck/parts.onnx](boardcheck/parts.onnx), trained by [bench/train_detector.py](bench/train_detector.py) on 554 photos of 134 real boards and on drawn boards. On 21 real boards it never learned from, run once: 71% of the parts 16 px and up got a box (the old finder: 16%), and 78% of those were named right. On 60 drawn test boards: 98% and 98%. Its limits are in the README: parts under about 10 px are mostly missed, and on my own hand-held photo it called the 7-segment display a Chip and missed the slide switches

## Decision 10: a proper review, and a fancier UI
AI suggested: nothing of the kind. It had reported the part finder as finished and offered only to redraw the architecture diagram
I decided: a review of the whole project against the brief, updated documents, and a fancier UI
Why: in my own words, "Conduct a proper review of this project to make the best possible solution- and update the deliverables and make a fancier UI as that carries marks"
Evidence: full chat, 30 November. What the review found and changed:
- **The check had never been run on a real photo.** [bench/real_check.py](bench/real_check.py) now does it: on 38 photos of 19 real boards held back, no part in place was called missing until the light turned harsh (2 of 811 then), and all 79 painted-out parts were called missing or sent to check by eye ([bench/RESULTS-real.md](bench/RESULTS-real.md)).
- **Running a real board through the app** showed 223 part names burying the photo. Names are now drawn only where there is room, and pointing at a box shows its name.
- **Two more AI reviewers**, started by the AI with no knowledge of its reasoning, one for the code and one for these documents against the brief.
  - The document reviewer found that this file had 14 decisions and 7 excerpts where the brief asks for 5 to 10 and 2 to 3, that RESEARCH.md still said "no training" after a trained network shipped, that the chat export had dropped one message of mine, and that the README screenshots dated from the first build. All fixed.
  - The code reviewer tried rotated, portrait, 12 to 108 megapixel, transparent, HEIC and non-photo files and found no wrong answer or crash in the checking engine. It found a dozen faults in the page. The worst: a second click while the first was still being answered left a naming box that could not be closed; the result screen did not fit a window under 870 px tall, which is most laptops; box outlines thinned to 1 px on phone-size photos; and photos could be checked against a parts list that had not been saved. All fixed. The server-side fixes have tests; the page fixes were checked in a browser at 1280x720 and 1280x620.
  - One limit it found is not fixed, only measured and written down: with a single part named, a photo of a different practice board passed the line-up test in 48 of 80 tries (2 parts: 5 of 80; 6 parts: 0 of 60).
- **A real board in the README.** The AI had promised that the downloaded photos would stay out of the repo, so it asked before showing one: "Add a real-board screenshot to the README? It would put one CC BY photo in the repo." I answered "Yes, add it".
- **The UI**: light and dark themes, a summary of every photo, arrow keys between photos, a dial showing how sure the app is about each part, a reload that returns to the same board and photo. Screenshots are in the [README](README.md).

## Choices the AI made while building, which I left in place

These were not put to me as options. The AI made them, measured them and reported them.

| Choice | Its measured reason | Where |
|---|---|---|
| Delete its own light-matching stage | It made results worse once each part was corrected by the ring of board around it. Photos fully right on the final boards: 97.3% with it, 98.1% without | [bench/RESULTS.md](bench/RESULTS.md); the code stays in [bench/dropped_light.py](bench/dropped_light.py) so the row can be reproduced |
| Judge each difference against the photo's own noise | A difference of 0.12 is damning in a sharp photo and ordinary in a blurred one. With two related changes it took development photos fully right from 94.1% to 96.9% | `noise_floor` in [boardcheck/evidence.py](boardcheck/evidence.py) |
| Keep a set of boards nobody has looked at | It had looked at its first test set while designing, so it demoted that set and drew 60 new boards to be run once after the method was frozen | `SPLITS` in [bench/dataset.py](bench/dataset.py); commit "Freeze the method before the final test run" |
| Refuse a photo that does not line up (grey CAN'T CHECK) | A photo of another board would otherwise get confident verdicts. Alignment quality on the right board: lowest 0.80 in 480 photos; on a different board: highest 0.02 in 60. The cut-off is 0.30 | [boardcheck/pipeline.py](boardcheck/pipeline.py) |
| Keep the bare-board vote, and not chase the black-board errors | It scored worse on the final boards (98.1% with it, 98.8% without), but changing it after seeing the final result would make that number meaningless. A later fix for black boards changed one answer in 320 photos and was not adopted | [RESEARCH.md](RESEARCH.md), "Black parts on black boards" |

## Chat excerpt #1
24 November. The four questions before any code, with the options (labels as shown) and my answers.

> AI: Which downloads may I make? All are build-time only; the finished app runs offline. Python packages go in a venv inside PCB/, nothing is installed globally.
> (Python packages / Archify / DINOv2-small weights / Real PCB photos)
> AI: How should the detector be built? The demo gives one good photo of an unseen board, so there is nothing to train on.
> (Benchmark, then choose (Recommended) / Classical only / Neural from the start)
> AI: When a part is a close call, what should the operator see?
> (Third state: check by eye (Recommended) / Always decide / Lean towards missing)
> AI: How should the user point out parts on the reference photo?
> (Click or drag (Recommended) / Drag boxes only / Auto-detect everything)
> me: "Python packages", "Benchmark, then choose (Recommended)", "Third state: check by eye (Recommended)", "Click or drag (Recommended)"

## Chat excerpt #2
27 November, getting ready for the demo. Two exchanges from the same day.

> me: i can't sit and name all the parts myself for testing now
> me: Create a db of some basic boards- arduino, esp32, 8085, pynq, basys- boolean and analog, and all similar kind of boards, so i don't have to sit and rename anything
> AI: A saved list of real boards (Arduino, ESP32, 8085 kit, PYNQ, Basys, Boolean) can't name the parts in YOUR photo by itself. The app needs each part's exact position in your own reference photo, and layouts differ between versions and clones (Uno R3 vs R4 vs cheap clones; many ESP32 and 8085 kit versions). Making up positions would give wrong answers. Which should I build instead?
> (Auto-name parts (Recommended) / Drawn look-alike boards / Both)
> me: "Auto-name parts (Recommended)"

> me: it is recognizing parts better
> me: but it is not enough
> me: At least for the boards i mentioned, let it know what each pin means
> AI: For Arduino Uno, ESP32 DevKit, 8085, PYNQ-Z2, Basys 3 and Boolean Board: what should knowing each pin's meaning do in the app? Note that the pin lists would come from the makers' official documents (I won't type them from memory), and none of this helps with an unseen interview board.
> (Label pins on the photo (Recommended) / Pin reference panel only / Name whole parts automatically)
> me: "Label pins on the photo (Recommended)"
> me: Let other be the optoin to choose those predetermined boards and allow us to teach it new boards for the interview

## Chat excerpt #3
29 and 30 November: making the app learn the parts. Two exchanges. The AI's questions are shortened where marked (…), and one line of mine is left out where marked; the full text is in the exported chat.

> me: but why can't we train the model to identify the parts regardless of the camera angle
> me: how is this supposed to be an ai model if i am only doing all the work
> AI: You're doing the setup. The AI does the checking.
> AI: Train the app to name parts by type, or finish the parts menu?
> (Train part types / Finish the parts menu)
> me: "Train part types"

> me: It is still not good enough
> me: still naming it parts instead of the actual name of that part- is this the best you can do
> me: (…)
> AI: On real boards the part namer leaves boxes as "Part n" because it has only seen drawn boards. Can I download a free set of 672 real circuit-board photos with every part labelled to retrain it? (…) The photos stay out of the repo. Only the trained model and a credit go in.
> (Yes, download it (Recommended) / No download)
> me: "Yes, download it (Recommended)"
> AI: I tested on the real photos. On 38 real boards, Find all parts boxes only about 1 in 12 parts, and only 11% of its boxes are on a real part, so names alone won't fix real boards. (…) Can I install it?
> (Yes, install it (Recommended) / No, namer only)
> me: "Yes, install it (Recommended)"

## Where the AI was wrong

Found by me or by trying it for real:

- Its first "Find all parts" took the commonest colour in the middle of the photo to be the board. Every test board filled the frame, so the tests passed. On my first real photo, a board held in my hand over a paper bag and a tiled floor, it boxed things on the bag.
- Its part-kind namer (decision 8) scored 99% on drawn boards, and it handed it over with no real photo to try it on. When I tried it, parts were still called Part n. Only then did it test on real labelled photos and find that only 11% of the old finder's boxes were on a real part.
- It took the commit author from a name saved on this computer without asking me. On 25 November the author on every commit was corrected to mine, with files, dates and messages unchanged.
- It told me twice the repo was still private without checking. I had already made it public.
- When the new version did not show on the Windows laptop, it suggested the browser might be showing an old copy of the page. The real cause was a `git pull` that had stopped with an error.

Found by its own checks, tests or reviewers:

- Its first Archify description drew the benchmark inside the running app. Archify's own check refused it.
- It drew the red result banner with red text on red. Found by looking at the page, not by a test.
- Its first evidence formula scored an empty patch as a perfect match. Tests written for the demo's failure modes caught that and three other faults the benchmark had not shown.
- A web search summary told it a paper used image subtraction and YOLO. The paper's abstract does not say so, and the claim was left out.
- Its own chat exporter would have shown the app's automatic summary of the conversation as a message from me. Later the same exporter was found to drop a message I typed while the AI was working. Both fixed.
- Its privacy check missed a GitHub account name in the exported chat. A wider scan caught it before the first push.
- After saying the downloaded photos would stay out of the repo, it tried to copy two of them into the tests. The tool's permission check stopped the copy.
- Its first build of the new Find all parts offered boxes 3 pixels wide on a small photo, which the app refuses to save. All tests passed; it showed up only when the AI pressed the button in the app's page on a real board photo.
- Its first check that OpenCV runs the trained network the same way as PyTorch reported a large difference. The check was wrong, not the network.
- The first draft of this file had two "pasted" excerpts that were not in the chat. The excerpts above are copied from the exported chat. A later draft had 14 decisions and 7 excerpts where the brief asks for 5 to 10 and 2 to 3; the AI had never counted them against the brief until decision 10.
- It wrote "155 boards" for the real photo set in three places. Counted by name there are 193.
- RESEARCH.md went on saying the method needs "no training" after a trained network had shipped.
- Every photo it tested the page with was 1,280 pixels wide, so it never saw that outlines thin out on a phone photo, or that the result screen needs a tall window. A reviewer measuring other sizes found both.
- On a board with hundreds of parts, each rename made the app measure every part again, about 4 seconds for 223 parts. It now measures only new or moved boxes.

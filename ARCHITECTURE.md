# Architecture

![BoardCheck architecture](docs/architecture.png)

Made with [Archify](https://github.com/tt-a1i/archify) 3.3.1 from
[docs/architecture.archify.json](docs/architecture.archify.json). Open
[docs/architecture.html](docs/architecture.html) in a browser for the interactive version.

Everything inside the frame runs on one laptop. There is no other service. The
benchmark and the detector's training sit outside it: they run before release, one
to fit the weights in `model.json`, the other to train `parts.onnx`, and the app
never imports either. When the operator names parts, Find all parts, a click and a
drawn box all ask the same detector for boxes and kinds (a click where it found
nothing falls back to a box drawn from edges). Checking a photo does not use it: a
part counts as missing by comparing with the good photo.

## What happens to one photo

1. **Decode** (`imaging.py`). Apply the phone's rotation tag, flatten transparency, cap the size. Unreadable files get a plain message.
2. **Align** (`align.py`). Propose up to four alignments (as taken, feature match, feature match near the parts, fine-tuned), score each on the board right around the named parts, keep the best. Then remove small local bends. If the best score is below 0.30 the photo is refused, not judged.
3. **Measure** (`evidence.py`). For each named part: shape, edges, the same two on the part's core, colour, outline, and whether the box now looks like bare board. The structural ones are divided by this photo's own noise floor, measured on board that should not have changed.
4. **Decide** (`decide.py`). A logistic regression over those seven numbers gives 0 to 1. Two cut-offs make three answers: in place, check by eye, missing.
5. **Show** (`static/app.js`). The boxes are mapped back on to the uploaded photo. Each part can be opened beside the good board, with a dial showing where its measurements fall between "in place" and "missing". A close call is the operator's to decide.

## Trade-offs

| I chose | I gave up | Why |
|---|---|---|
| Compare with one reference photo | Learning what each part type looks like, for checking | The demo board is unseen and there is one good photo of it. There is nothing to train on. |
| A small trained network that finds and names the parts (`detect.py`, run through OpenCV) | Names for parts it saw too few of (displays, fuses, batteries), and being told how sure it is | Trained on 554 photos of 134 real boards plus drawn boards. On real boards it never saw, it boxes 71% of the parts 16 px and up and names 78% of those right. It only proposes boxes and names: whether a part is missing is still decided by comparing with the good photo, which works on a board nobody has labelled. |
| Measurements plus a 7-weight model | A neural network's tolerance of odd textures | Runs in about a second or less on a CPU, the whole model is seven numbers in `model.json`, and every verdict can be explained. A network (DINOv2) was considered but **not measured**; see RESEARCH.md. |
| Noise floor per photo | Fixed thresholds that are easier to reason about | The same difference is damning in a clean photo and ordinary in a blurred one. |
| Three answers | The brief's simpler OK / missing | A wrong OK ships a bad board. An honest "look here" costs a glance. OK is only green when nothing is missing and nothing is in doubt. |
| Refuse photos that do not line up | Always giving an answer | Judging the wrong board produces confident nonsense. |
| Only named parts are checked | Finding any other damage | That is what the brief asks for. An unnamed part can go missing without a word. |
| Local web page | A native desktop app | Same page on Mac, Windows and Linux, nothing to compile. The cost is a terminal window that has to stay open. |
| Files in `data/` | A database | Nothing to install, and a board can be copied by copying its folder. It would not suit many stations writing at once. |
| Plain JavaScript | A framework | No build step and no packages to fetch, so nothing can break offline. |

## Where it will fail

- A part nearly the same colour as the board, with its pads left behind, in poor light. The app warns while you name such a part ("Faint", "Hard to see").
- A perfectly plain board on which every named part is missing. There is nothing left to align to, so the photo is refused.
- A part swapped for a similar one, or fitted backwards. That is a different job from "missing".
- A different board, when only one or two parts are named. The line-up test looks at the board around the named parts, and one part gives it little to go on: with one part named, a photo of another practice board passed it in 48 of 80 tries; with six named, 0 of 60. Name several parts spread over the board.
- A real board with a part really removed has not been photographed and tested. The check is measured on drawn boards, and on real photos with parts painted out ([bench/RESULTS-real.md](bench/RESULTS-real.md)).
- A camera moved far enough to see the sides of tall parts. The brief says the camera is fixed.

## Safety of the local server

It listens on 127.0.0.1 only and rejects any other Host header, so another website cannot talk to it. A content security policy lets the page load from this server and nowhere else. Board ids are checked before they become paths. Uploads are capped at 40 MB and 160 megapixels.

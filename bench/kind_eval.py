"""How well does Find all parts name parts by their kind?

The whole path the app takes: Find all parts boxes a photo of a good board, then
boardcheck/kinds.py names each box ("Resistor 3") or leaves it "Part n". A box
belongs to a real part when it overlaps it with IoU > 0.5, and is not a part when
it overlaps nothing (IoU < 0.15); boxes in between cut a part in half or join two.

Run on the development boards while designing, and once at the end on the test
boards, which nothing was tuned on:

    python -m bench.kind_eval 500 540
    python -m bench.kind_eval 900 960
"""
import sys
from collections import Counter

from bench.fit_kinds import iou, photos
from boardcheck.kinds import SHOWN, guess
from boardcheck.suggest import find_parts


def main(first, last):
    tally = {"board": Counter(), "busy": Counter()}
    per = {}
    confused = Counter()
    for seed in range(first, last):
        for i, (ph, truth) in enumerate(photos(seed)):
            t = tally["busy" if i == 4 else "board"]
            found = find_parts(ph)
            for box, (name, _) in zip(found, guess(ph, found)):
                best = max(truth, key=lambda q: iou(box, q[0]))
                o = iou(box, best[0])
                if o < .15:
                    t["junk"] += 1
                    t["junk named"] += name is not None
                    continue
                if o <= .5:
                    t["partial"] += 1
                    continue
                want = SHOWN[best[1]]
                t["parts"] += 1
                t["right" if name == want else "unnamed" if name is None else "wrong"] += 1
                if i < 4:
                    c = per.setdefault(want, Counter())
                    c["n"] += 1
                    c["right"] += name == want
                    if name and name != want:
                        confused[(want, name)] += 1
    for where, t in tally.items():
        n = max(1, t["parts"])
        print(f"{'Board fills the photo' if where == 'board' else 'Held small in a busy photo'}: "
              f"{t['parts']} real parts boxed: {t['right']} named right ({t['right'] / n:.1%}), "
              f"{t['wrong']} named wrong ({t['wrong'] / n:.1%}), {t['unnamed']} left as Part n ({t['unnamed'] / n:.1%}). "
              f"{t['junk']} boxes on no part, {t['junk named']} of them given a name; {t['partial']} boxes on part of a part.")
    print("By kind (board fills the photo):")
    for want, c in sorted(per.items(), key=lambda kv: -kv[1]["n"]):
        print(f"  {want:11s} {c['right']}/{c['n']} ({c['right'] / c['n']:.0%})")
    if confused:
        print("Most common mix-ups:", ", ".join(f"{a} called {b} ×{n}" for (a, b), n in confused.most_common(6)))


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))

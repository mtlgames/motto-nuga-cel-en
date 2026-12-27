"""Is the text centred that the game centres? python -X utf8 tools/centred.py [-v]    Exit 1 if a box is off centre.

Measures the empty pixels left and right of the ink (the skill's inkbox.py) in
- every choice of the event tour (work/qa/tour), both answers;
- the boxes of docs/centred.tsv: scene (work/qa/scenes/NAME.png), x,y,w,h inside the box, text colour R,G,B or - (then
  ink is what differs from the box's most common colour), most difference in pixels, what it is."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE))
from skill import SCRIPTS

sys.path.append(SCRIPTS)
import inkbox

ROOT = HERE.parent
QA = ROOT / "work" / "qa"
LIST = ROOT / "docs" / "centred.tsv"
ANSWERS = ((123, 129, 233, 15), (123, 146, 233, 15))    # the highlight's width, first and second answer
ANSWER_INK, ANSWER_TOLERANCE = (49, 28, 24), 4          # a letter's gap behind it counts as text: 1 px to the left


def boxes():
    """(shot, box, ink colour or None, tolerance, what)"""
    for log in sorted((QA / "tour" / "ev").glob("*/lines.tsv")):
        for row in log.read_text(encoding="utf-8").splitlines():
            line, kind = row.split("\t")[:2]
            shot = log.parent / f"{int(line) if line.isdigit() else 0:04d}.png"
            if kind == "choice" and shot.is_file():
                for n, box in enumerate(ANSWERS, 1):
                    yield shot, box, ANSWER_INK, ANSWER_TOLERANCE, f"ev{int(log.parent.name)}:{line} answer {n}"
    for row in LIST.read_text(encoding="utf-8").splitlines():
        if row and row[0] != "#":
            scene, box, ink, tolerance, what = row.split("\t")
            yield (QA / "scenes" / f"{scene}.png", tuple(map(int, box.split(","))),
                   None if ink == "-" else tuple(map(int, ink.split(","))), int(tolerance), f"{scene}: {what}")


def main():
    count, wrong, images = 0, 0, {}
    for shot, box, ink, tolerance, what in boxes():
        count += 1
        if not shot.is_file():
            print(f"{what}: no shot {shot.relative_to(ROOT)}")
            wrong += 1
            continue
        if shot not in images:
            images = {shot: inkbox.read_png(str(shot))}
        _, _, depth, rows = images[shot]
        found = inkbox.margins(rows, depth, box, ink=ink)
        off = found is None or abs(found[0] - found[1]) > tolerance
        wrong += off
        if off or "-v" in sys.argv:
            print(f"{what}: " + ("no ink" if found is None else f"left {found[0]} right {found[1]}")
                  + "  OFF CENTRE" * off)
    print(f"{count} centred boxes, {wrong} off centre or missing")
    return 1 if wrong or not count else 0


if __name__ == "__main__":
    sys.exit(main())

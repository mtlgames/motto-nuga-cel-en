"""Draw the English glyphs from an open font into fonts/latin.png + .tsv, and the same letters turned sideways (names on
the battle cards) into fonts/spine.png + .tsv; tools/engine.py installs them.
usage: python -X utf8 tools/fontgen.py TTF [--size PX] [--weight W] [--stretch X] [--out DIR]   (docs/fonts.md)

One 32x30 cell per glyph, 16 to a row, 1 bit per pixel, in the layout of the game's own font: baseline on row 23,
column 0 left free for the outline the game adds. latin.tsv: code, glyph width (last inked column + 3), advance (both
in font units; the engine multiplies by the text's scale), character."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CELL_W, CELL_H, COLUMNS = 32, 30, 16
BASELINE = 23       # the original letters stand on 25 with their descenders squeezed; 23 leaves room for real ones
LEFT = 1            # columns before the pen position: room for the outline
MAX_INK = 28        # last column the engine copies with its outline
OVERSAMPLE = 8
# cp932 codes given a narrow glyph; the Japanese font draws these 30 wide
PUNCTUATION = {0x815C: "—", 0x8163: "…", 0x8165: "‘", 0x8166: "’", 0x8167: "“", 0x8168: "”"}
# ASCII codes no text uses, lent to letters cp932 lacks (tools/text.py encodes them)
LENT = {0x5C: "é", 0x5E: "ñ", 0x60: "É", 0x7C: "ü", 0x7B: "ö", 0x7D: "♥"}


def characters():
    out = {code: chr(code) for code in range(0x20, 0x7F)}
    out.update(LENT)
    out.update(PUNCTUATION)
    return out


def letters():
    out = {code: chr(code) for code in range(0x20, 0x7F)}
    out.update(LENT)
    return out


HEART = ["...####...####...", "..######.######..", ".###############.", "#################", "#################",
         "#################", "#################", ".###############.", ".###############.", "..#############..",
         "...###########...", "....#########....", ".....#######.....", "......#####......", ".......###.......",
         "........#........"]


def draw(font, char, tracking, stretch):
    """(cell image, width, advance) of one character."""
    cell = Image.new("L", (CELL_W, CELL_H))
    if char == "♥":
        for y, row in enumerate(HEART):
            for x, dot in enumerate(row):
                if dot == "#":
                    cell.putpixel((LEFT + 1 + x, 9 + y), 255)
        return cell, LEFT + 1 + len(HEART[0]) + 2, len(HEART[0]) + 3
    big = Image.new("L", (round(CELL_W * OVERSAMPLE / stretch), CELL_H * OVERSAMPLE))
    left = min(0, font.getbbox(char, anchor="ls")[0])   # a letter reaching left of its pen (j) is pushed right
    ImageDraw.Draw(big).text((LEFT * OVERSAMPLE / stretch - left, (BASELINE + 1) * OVERSAMPLE), char, 255, font,
                             anchor="ls")
    cell = big.resize((CELL_W, CELL_H), Image.Resampling.BOX).point(lambda v: 255 if v >= 112 else 0)
    advance = round((font.getlength(char) - left) / OVERSAMPLE * stretch + tracking)
    box = cell.getbbox()
    if box and box[2] - 1 > MAX_INK:
        raise ValueError(f"{char!r} is {box[2]} columns wide")
    return cell, (box[2] if box else advance) + 2, advance


def generate(ttf, size, weight, tracking, stretch, chars, sideways=False):
    """(sheet, [(code, width, advance, character)]). Sideways glyphs are turned clockwise, read from top to bottom."""
    font = ImageFont.truetype(ttf, round(size * OVERSAMPLE))
    if weight:
        font.set_variation_by_axes([weight])
    sheet = Image.new("L", (CELL_W * COLUMNS, CELL_H * -(-len(chars) // COLUMNS)))
    rows = []
    for i, (code, char) in enumerate(sorted(chars.items())):
        cell, width, advance = draw(font, char, tracking, stretch)
        if sideways:
            cell = cell.crop((0, 0, CELL_H, CELL_H)).transpose(Image.Transpose.ROTATE_270)
        sheet.paste(cell, (i % COLUMNS * CELL_W, i // COLUMNS * CELL_H))
        rows.append((code, width, advance, char))
    return sheet, rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ttf")
    ap.add_argument("--size", type=float, default=27)
    ap.add_argument("--weight", type=int, help="for a variable font")
    ap.add_argument("--tracking", type=float, default=0.5, help="added to every advance: the outline takes room")
    ap.add_argument("--stretch", type=float, default=0.88, help="horizontal scale: the game shows text widened")
    ap.add_argument("--out", default=Path(__file__).resolve().parents[1] / "fonts")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, stretch, chars in (("latin", args.stretch, characters()), ("spine", 1.0, letters())):
        sheet, rows = generate(args.ttf, args.size, args.weight, args.tracking, stretch, chars, name == "spine")
        sheet.convert("1").save(out / f"{name}.png")
        (out / f"{name}.tsv").write_text("".join(f"{c:x}\t{w}\t{a}\t{ch}\n" for c, w, a, ch in rows),
                                         encoding="utf-8", newline="\n")
        print(f"{name}: {len(rows)} glyphs, average advance of a-z "
              f"{sum(a for c, _, a, _ in rows if 97 <= c <= 122) / 26:.1f}")

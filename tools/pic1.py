"""PIC1.PNG, the picture behind the game in the PSP's menu: its Japanese blurb in English.

    python -X utf8 tools/pic1.py     compare sheet in work/gfx/out/pic1.png (build.py calls redraw())"""
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.append(str(Path(__file__).resolve().parent))
import gfx

PATH = "/PSP_GAME/PIC1.PNG"
BLURB = (r"This is the continent known as “Tokyo 23”.\n"
         r"It is split into 23 wards whose leaders\n"
         r"fight day and night to unite the world.\n"
         r"Politics, order, daily life: all is in chaos...\n"
         r"You lead the Red Lance army of Minato,\n"
         r"one of those 23 wards. For the sake of\n"
         r"peace, unite the world!!")
BOX = (172, 124, 304, 134)
STYLE = {"font": "MPLUSRounded1c-Bold.ttf", "size": 14.5, "gap": 18.5, "fill": "#000000", "stroke": "#ffffff:2.5"}


def redraw(png):
    """The PNG's bytes with the blurb in English."""
    old = np.array(Image.open(io.BytesIO(png)).convert("RGBA"))
    ink = "ink:#000000/110/5"    # black letters with a white rim: the rim goes with the growth
    new = gfx.clean(old, old, BOX, ink)
    art, middle = gfx.letters(BLURB, STYLE, BOX[2])
    new = gfx.place(new, art, middle, BOX, STYLE)
    out = io.BytesIO()
    Image.fromarray(new[..., :3], "RGB").save(out, "PNG", optimize=True)
    return out.getvalue()


if __name__ == "__main__":
    import build
    import iso9660
    with open(build.ROM, "rb") as f:
        lba, size = next((a, n) for p, a, n, _ in iso9660.listing(f) if p == PATH)
        f.seek(lba * 2048)
        before = f.read(size)
    after = redraw(before)
    sheet = Image.new("RGB", (964, 272))
    for x, data in ((0, before), (484, after)):
        sheet.paste(Image.open(io.BytesIO(data)).convert("RGB"), (x, 0))
    target = gfx.WORK / "out" / "pic1.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target)
    print(f"{target}: {len(before)} -> {len(after)} bytes")

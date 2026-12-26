"""Extract every unique ART2 image and contact-sheet them.
usage: python -X utf8 tools/recon/art_sheets.py NAME.uni
Writes work/art/NAME/<md5>.png, index.tsv (md5, id, path, bpp, w, h, name), sheet_NNN.png (labelled with md5)."""
import hashlib
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.append(str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parent))
import art2
import scan_uni
import uni

W, H = 1600, 1600


def main(name, thumb="512"):
    thumb = int(thumb)
    out = Path("work/art") / name.split(".")[0]
    out.mkdir(parents=True, exist_ok=True)
    seen, rows, errors = {}, [], 0
    for ident, _, b in uni.members("work/disc/PSP_GAME/USRDIR/Data/" + name):
        blobs = scan_uni.gunzip_all(b) if b[:2] == b"\x1f\x8b" else [b]
        for gi, blob in enumerate(blobs):
            for path, leaf in scan_uni.leaves(blob, f"{gi}"):
                if leaf[:4] != b"ART2":
                    continue
                key = hashlib.md5(leaf).hexdigest()[:10]
                bpp, w, h, label = art2.header(leaf)
                rows.append(f"{key}\t{ident}\t{path}\t{bpp}\t{w}\t{h}\t{label}\n")
                if key in seen:
                    continue
                try:
                    img = art2.decode(leaf)
                except ValueError as e:
                    errors += 1
                    print(ident, path, e)
                    continue
                img.save(out / f"{key}.png")
                seen[key] = img.size
    (out / "index.tsv").write_text("".join(rows), encoding="utf-8")
    sheet, x, y, line, n = Image.new("RGB", (W, H), (60, 90, 60)), 0, 0, 0, 0
    draw = ImageDraw.Draw(sheet)
    for key in seen:
        img = Image.open(out / f"{key}.png")
        img.thumbnail((thumb, thumb))
        cw, ch = max(img.width, 80), img.height + 12
        if x + cw > W:
            x, y, line = 0, y + line + 4, 0
        if y + ch > H:
            sheet.save(out / f"sheet_{n:03}.png")
            sheet, x, y, line, n = Image.new("RGB", (W, H), (60, 90, 60)), 0, 0, 0, n + 1
            draw = ImageDraw.Draw(sheet)
        draw.text((x, y), key, fill=(255, 255, 0))
        sheet.paste(img, (x, y + 12), img)
        x, line = x + cw + 4, max(line, ch)
    sheet.save(out / f"sheet_{n:03}.png")
    print(name, "refs", len(rows), "unique", len(seen), "errors", errors, "sheets", n + 1)


if __name__ == "__main__":
    main(*sys.argv[1:])

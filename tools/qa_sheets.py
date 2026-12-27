"""Contact sheets for the visual review (qa_gate.py, vqa.py), every tile with its id above it.
usage: python -X utf8 tools/qa_sheets.py [GROUP..] [--iso ISO]     into work/qa/sheets/GROUP/

dialogue   the text box of every line of the event tour (work/qa/tour), 2x, one or more sheets per event; whole frames
           for the tutorials' lessons
choice     the choices of the tour, whole frames
menu       every other scene of regen.py (work/qa/scenes), 2x: English left, the original (work/qa/jp) right
table      every string of the menu tables in the game's own window (work/qa/swap), 2x
story      the pages of the gallery's side stories (work/qa/stories), 2x
label      every redrawn graphics label where the game draws it, 3x (work/qa/pictures, debug/pictures.py)
A sheet is written again only when its picture changed, so that qa_gate.py keeps the verdicts of the others. With --iso
it also gets a new time, which tells `qa_gate.py init` that it shows that image; exit 1 where that is not so: an event
the tour has not played on it, or a shot that is older than it."""
import argparse
import io
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageStat

HERE = Path(__file__).resolve().parent
sys.path += [str(HERE), str(HERE / "debug")]
import gfx
import pictures

ROOT = HERE.parent
QA = ROOT / "work" / "qa"
SHEETS = QA / "sheets"
TEXT_BOX = (0, 164, 480, 108)          # name plate and balloon of the event screen: x, y, w, h
SIDE = 1960                            # readers shrink a larger picture
CAPTION, GAP, DARK = 12, 4, (48, 0, 64)
NOT_PLAYED = {"tutorial"}              # the sample script 599: only the warp opens it (docs/re/text.md, "Not extracted")
IMAGE = {"built": 0.0, "old": []}      # --iso: when the image was built, and the shots that are older


def crop(image, box=None, zoom=1):
    if box:
        x, y, w, h = box
        image = image.crop((x, y, x + w, y + h))
    return image.resize((image.width * zoom, image.height * zoom), Image.NEAREST) if zoom > 1 else image


def shot(path):
    if path.stat().st_mtime < IMAGE["built"] and not path.is_relative_to(QA / "tour") and not path.is_relative_to(QA / "jp"):
        IMAGE["old"].append(path)
    with Image.open(path) as image:
        return image.convert("RGB")


def write(group, name, tiles):
    """Lay out (caption, image) tiles in rows; returns the sheets' names."""
    pages, page, x, y, row = [], [], 0, 0, 0
    for caption, image in tiles:
        w, h = image.width + GAP, image.height + CAPTION + GAP
        if x + w > SIDE and x:
            x, y, row = 0, y + row, 0
        if y + h > SIDE and page:
            pages.append(page)
            page, x, y, row = [], 0, 0, 0
        page.append((x, y, caption, image))
        x, row = x + w, max(row, h)
    pages += [page] if page else []
    names = []
    for n, page in enumerate(pages, 1):
        size = max(x + i.width for x, _, _, i in page), max(y + CAPTION + i.height for _, y, _, i in page)
        sheet = Image.new("RGB", size, DARK)
        draw = ImageDraw.Draw(sheet)
        for x, y, caption, image in page:
            draw.text((x + 2, y), caption.encode("latin-1", "replace").decode("latin-1"), fill=(255, 255, 255))
            sheet.paste(image, (x, y + CAPTION))
        data = io.BytesIO()
        sheet.save(data, "PNG")
        path = SHEETS / group / f"{name}_{n:02d}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.is_file() or path.read_bytes() != data.getvalue():
            path.write_bytes(data.getvalue())
        elif IMAGE["built"]:
            path.touch()
        names.append(path.name)
    return names


def tour_frames(kinds):
    """(event, line, frame) of the tour's shots whose first line is of one of `kinds`."""
    for log in sorted((QA / "tour" / "ev").glob("*/lines.tsv")):
        for row in log.read_text(encoding="utf-8").splitlines():
            line, kind = row.split("\t")[:2]
            if kind in kinds and (frame := log.parent / f"{int(line):04d}.png").is_file():
                yield log.parent.name, int(line), frame


def dialogue():
    for kind, box in ("line", TEXT_BOX), ("lesson", None):       # a lesson's bar has no fixed place on the screen
        events = {}
        for event, line, frame in tour_frames({kind}):
            events.setdefault(event, []).append((f"ev{int(event)}:{line}", frame))
        for event, frames in events.items():
            yield event + "_lesson" * (kind == "lesson"), \
                [(caption, crop(shot(frame), box, 2)) for caption, frame in frames]


def choice():
    yield "choice", [(f"ev{int(event)}:{line}", shot(frame)) for event, line, frame in tour_frames({"choice"})]


def pair(left, right):
    both = Image.new("RGB", (left.width + GAP + (right.width if right else 0), left.height), DARK)
    both.paste(left, (0, 0))
    if right:
        both.paste(right, (left.width + GAP, 0))
    return both


def menu():
    rows = (HERE / "debug" / "scenes.tsv").read_text(encoding="utf-8").splitlines()
    names, tiles = sorted({row.split("\t")[0] for row in rows if row and row[0] not in "#@"} - NOT_PLAYED), []
    for path in (QA / "scenes" / f"{name}.png" for name in names):
        if path.is_file():
            twin = QA / "jp" / "scenes" / path.name
            tiles.append((f"{path.stem}   (right: the original)" if twin.is_file() else path.stem,
                          pair(crop(shot(path), None, 2), crop(shot(twin), None, 2) if twin.is_file() else None)))
    for n in range(0, len(tiles), 3):
        yield f"menu{n // 3:02d}", tiles[n:n + 3]


def table():
    hosts = (HERE / "debug" / "swap_hosts.tsv").read_text(encoding="utf-8").splitlines()
    boxes = {row.split("\t")[0]: row.split("\t")[5] for row in hosts if row and row[0] != "#"}
    for log in sorted((QA / "swap").glob("*/shown.tsv")):
        host, frames = log.parent.name, {}
        for row in log.read_text(encoding="utf-8").splitlines():
            name, key = row.split("\t")[:2]
            frames.setdefault(name, []).append(key)
        box = tuple(map(int, boxes[host].split(",")))
        yield host, [(" ".join(keys)[:box[2] // 3], crop(shot(log.parent / name), box, 2))
                     for name, keys in frames.items() if (log.parent / name).is_file()]


def story():
    for folder in sorted((QA / "stories").glob("[0-9]*")):
        yield f"story{folder.name}", [(f"story {folder.name} page {int(p.stem)}", crop(shot(p), None, 2))
                                      for p in sorted(folder.glob("[0-9]*.png"))]


def small():
    """The signs and the lettering of the design sheets, 8x, each from the frame where it stands out most."""
    best = {}
    for log in sorted((QA / "pictures").glob("*/seen.tsv")):
        for row in log.read_text(encoding="utf-8").splitlines():
            texture, where, text, frame, box = row.split("\t")
            x, y, w, h = map(int, box.split(","))
            if not where.startswith(("signs.tsv", "sheets.tsv")) or h > 26 or w > 110 or len(text) == 1:
                continue            # single letters are parts of a curved banner
            left, top = max(0, x - 6), max(0, y - 6)
            tile = crop(shot(log.parent / frame), (left, top, min(480, x + w + 6) - left, min(272, y + h + 6) - top), 8)
            contrast = ImageStat.Stat(tile.convert("L")).stddev[0]
            if contrast > best.get((texture, where), (0,))[0]:
                best[texture, where] = contrast, f"{texture} {log.parent.name} {frame[:-4]}", tile
    return [(caption, tile) for _, caption, tile in best.values()]


def label():
    """One tile for each redrawn texture on each frame that pictures.py kept: the part of the screen its labels are in."""
    for log in sorted((QA / "pictures").glob("*/seen.tsv")):
        places = {}
        for row in log.read_text(encoding="utf-8").splitlines():
            texture, _, _, frame, box = row.split("\t")
            places.setdefault((frame, texture), []).append(tuple(map(int, box.split(","))))
        parts, whole = {}, {}            # (frame, part of it): textures; texture: how many whole frames show it
        for (frame, texture), boxes in places.items():
            left, top = (max(0, min(b[i] for b in boxes) - 28) for i in (0, 1))
            right = min(480, max(b[0] + b[2] for b in boxes) + 28)
            bottom = min(272, max(b[1] + b[3] for b in boxes) + 28)
            if (right - left, bottom - top) == (480, 272):       # a battle effect: two of its frames will do
                whole[texture] = whole.get(texture, 0) + 1
            if right > left and bottom > top and whole.get(texture, 0) < 3:
                parts.setdefault((frame, (left, top, right - left, bottom - top)), []).append(texture)
        yield log.parent.name, [(f"{' '.join(textures)} {frame[:-4]}",
                                 crop(shot(log.parent / frame), box, 3 if box[2] < 320 else 2))
                                for (frame, box), textures in parts.items()]
    yield "small", small()
    yield "events", [(f"{texture} ev{int(frame.parent.name)}:{int(frame.stem)}", crop(shot(frame), None, 2))
                     for texture, frame in pictures.in_events(gfx.rows()).items()]


GROUPS = {"dialogue": dialogue, "choice": choice, "menu": menu, "table": table, "story": story, "label": label}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("groups", nargs="*")
    ap.add_argument("--iso", help="the image the shots were made on")
    args = ap.parse_args()
    if unknown := set(args.groups) - set(GROUPS):
        ap.error(f"no group {sorted(unknown)}")
    if args.iso:
        IMAGE["built"] = Path(args.iso).stat().st_mtime
        from_tour = {"dialogue", "choice"} & set(args.groups or GROUPS)
        if from_tour and subprocess.run([sys.executable, "-X", "utf8", str(HERE / "tour.py"), "--check", "--iso", args.iso],
                                        stdin=subprocess.DEVNULL).returncode:
            return 1
    for group in args.groups or GROUPS:
        made = [name for sheet, tiles in GROUPS[group]() if tiles for name in write(group, sheet, tiles)]
        for old in (SHEETS / group).glob("*.png"):
            if old.name not in made:
                old.unlink()
        print(f"{group}: {len(made)} sheets")
    if IMAGE["old"]:
        print(f"{len(IMAGE['old'])} shots are older than {args.iso}:", *sorted({str(p.parent) for p in IMAGE["old"]}), sep="\n  ")
    return 1 if IMAGE["old"] else 0


if __name__ == "__main__":
    sys.exit(main())

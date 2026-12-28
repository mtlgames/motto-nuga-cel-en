"""Text drawn as graphics, in English. Every ART2 texture named in gfx/*.tsv is redrawn from the original at build time:
its Japanese is cleared label by label, and English is set in the fonts of fonts/ (docs/fonts.md).

    python -X utf8 tools/gfx.py extract              once: keep the raw textures of the survey in work/gfx/raw/
    python -X utf8 tools/gfx.py show ID [--zoom 3] [--crop x,y,w,h] [--blobs]   the original with a pixel ruler
                                                     (--blobs: numbers and prints the boxes of separate pieces of ink)
    python -X utf8 tools/gfx.py render GROUP|ID ...  compare sheets in work/gfx/out/: original left, English right
                                                     (--zoom N, --crop x,y,w,h)
    python -X utf8 tools/gfx.py check [GROUP ...]    every row renders and fits; with no group also: every texture of the
                                                     survey (docs/re/graphics_*.tsv) is redrawn or in gfx/kept.tsv
    python -X utf8 tools/gfx.py edges [--accept]     boxes whose edge cuts original ink: leftover strokes, or art that
                                                     touches the lettering. Fails on any that is not in
                                                     docs/re/graphics_edges_ok.tsv; look at the redraw, then --accept

gfx/<group>.tsv, tab separated, one row per label, `#` starts a comment line:

    texture   box        clear   text        style   options
    21586d7b  8,4,60,14  none    Confirm     help    align=l

texture  ids of docs/re/graphics_*.tsv, comma separated when the same label sits at the same place in several
box      x,y,w,h in pixels. The rectangle that `clear` cleans; the text goes inside it unless `at=` says otherwise
clear    what takes the place of the Japanese:
           clear           transparent
           fill:#rrggbb[aa]  one colour
           col:X           each row of the box takes the colour of column X of the texture (horizontal bars)
           row:Y           each column of the box takes the colour of row Y (vertical bars)
           copy:X,Y        the same-sized rectangle at X,Y (before any change to the texture); copy:ID@X,Y takes it
                           from the original of texture ID
           ink:#rrggbb/T[/G] only pixels within T (0-442) of that colour go, grown by G (default 2), filled from around
           ramp:#rrggbb/T[/G]|x,#c|x,#c..  like ink (G default 1), filled with the colour that runs through these columns
           inpaint[:G]     everything in the box is filled in from its border
           quad:#rrggbb/x,y/x,y/x,y/x,y  one colour, only inside the shape with these corners (a tilted sign face)
           none            nothing (a second label in a box already cleaned)
text     `\\n` breaks the line; empty = only clear
style    a name in gfx/styles.json: font, size, fill, strokes, and any option below as a default
options  key=value, separated by spaces, over the style:
           at=x,y,w,h  box of the text       align=l|c|r   valign=t|m|b    size=N       dx=N dy=N shift
           xscale=F widest letters allowed   minx=F narrowest (default 0.6)            rotate=90|-90|degrees
           fill=#rrggbb[aa] or #top>#bottom (gradient)     stroke=#rrggbb:W[,#rrggbb:W] inner first
           shadow=dx,dy,#rrggbbaa            gap=N line pitch in pixels                tracking=N
           mirror=1    the box is flipped left to right (battle effects the game draws the other way round)
Text too wide for its box is narrowed down to `minx`; still too wide is an error. Pixels outside the boxes never change."""
import hashlib
import json
import os
import re
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.append(str(Path(__file__).resolve().parent))
import art2

ROOT = Path(__file__).resolve().parents[1]
GFX, FONTS, WORK = ROOT / "gfx", ROOT / "fonts", ROOT / "work" / "gfx"
SURVEY = [ROOT / "docs/re/graphics_ui.tsv", ROOT / "docs/re/graphics_cg.tsv"]
SS = 4                       # letters are drawn this much larger, then scaled down
DONOR = re.compile(r"\bcopy:([0-9a-f]{10})@")
OPTIONS = {"at", "align", "valign", "size", "dx", "dy", "xscale", "minx", "rotate", "fill", "stroke", "shadow", "gap",
           "tracking", "font", "mirror"}


# ---- ART2 in and out ----

def length(raw):
    """Bytes of the texture at the start of `raw`: some copies carry padding."""
    bpp, w, h, _ = art2.header(raw)
    return 32 + w * h * bpp // 8 + {4: 64, 8: 1024}.get(bpp, 0)


def ident(raw):
    return hashlib.md5(raw).hexdigest()[:10]


def opaque(raw):
    """The alpha that is opaque in this file: 0x80 in most (a few palette entries go over it), 255 in the pictures of
    the tutorials, the options board and four battle effects. There 0x80 is half transparent in the game."""
    alpha = np.asarray(art2.decode(raw))[..., 3]
    return 255 if (alpha > 128).sum() > (alpha == 128).sum() else 128


def load(raw):
    """RGBA array with alpha 0-255."""
    out, full = np.array(art2.decode(raw)).astype(np.uint16), opaque(raw)
    out[..., 3] = np.minimum(255, (out[..., 3] * 255 + full // 2) // full)
    return out.astype(np.uint8)


def store(raw, new):
    """`raw` with the pixels of `new` (RGBA, alpha 0-255). Untouched pixels keep their palette index."""
    bpp, w, h, _ = art2.header(raw)
    old = load(raw)
    changed = (old != new).any(axis=2) & ((old[..., 3] > 0) | (new[..., 3] > 0))    # clear stays clear
    if not changed.any():
        return raw
    want, full = new.astype(np.uint16), opaque(raw)
    want[..., 3] = (want[..., 3] * full + 127) // 255
    want = want.astype(np.uint8)
    size = w * h * bpp // 8
    head, tail = raw[:32], raw[length(raw):]
    if bpp == 32:
        pixels = np.frombuffer(raw, np.uint8, size, 32).reshape(h, w, 4).copy()
        pixels[changed] = want[changed]
        return head + pixels.tobytes() + tail
    count = 1 << bpp
    data = np.frombuffer(raw, np.uint8, size, 32)
    index = np.stack([data & 15, data >> 4], 1).reshape(h, w).copy() if bpp == 4 else data.reshape(h, w).copy()
    palette = art2.ordered(np.frombuffer(raw, np.uint8, count * 4, 32 + size).reshape(count, 4)).copy()
    used = np.zeros(count, bool)
    used[np.unique(index[~changed])] = True
    colours, inverse, counts = np.unique(want[changed], axis=0, return_inverse=True, return_counts=True)
    colours[colours[:, 3] == 0] = 0
    free = np.flatnonzero(~used)
    if len(free):
        have = palette[used] if used.any() else np.zeros((0, 4), np.uint8)
        palette[free] = 0
        if (colours[:, 3] == 0).any() and not (len(have) and (have[:, 3] == 0).any()):
            free, have = free[1:], np.concatenate([have, np.zeros((1, 4), np.uint8)])    # one exactly clear entry
        if len(free):
            extra = pick(colours, counts, len(free), have, full)
            palette[free[:len(extra)]] = extra
    nearest = distance(colours, palette, full).argmin(axis=1)
    index[changed] = nearest[inverse.reshape(-1)]
    if bpp == 4:
        flat = index.reshape(-1, 2)
        pixels = (flat[:, 0] | flat[:, 1] << 4).astype(np.uint8)
    else:
        pixels = index.astype(np.uint8)
    return head + pixels.tobytes() + art2.ordered(palette).tobytes() + tail


def weigh(colours, full):
    """Colour as it shows: RGB counts for nothing where it is transparent."""
    c = colours.astype(np.float64)
    alpha = np.minimum(c[:, 3:], full) / full
    return np.concatenate([c[:, :3] * alpha, alpha * 255 * 1.5], axis=1)


def distance(a, b, full):
    a, b = weigh(a, full), weigh(b, full)
    return ((a[:, None, :] - b[None, :, :]) ** 2).sum(axis=2)


def pick(colours, counts, room, have, full):
    """At most `room` colours that serve `colours` best beside the palette entries `have` already there."""
    if len(have):
        off = distance(colours, have, full).min(axis=1)
        colours, counts = colours[off > 12], counts[off > 12]
    if len(colours) <= room:
        return colours
    centres = [int(np.argmax(counts))]              # farthest-point start, then k-means
    gap = distance(colours, colours[centres], full)[:, 0]
    while len(centres) < room:
        centres.append(int(np.argmax(gap * np.sqrt(counts))))
        gap = np.minimum(gap, distance(colours, colours[centres[-1:]], full)[:, 0])
    means = colours[centres].astype(np.float64)
    for _ in range(12):
        label = distance(colours, means, full).argmin(axis=1)
        for k in range(room):
            if (m := label == k).any():
                means[k] = np.average(colours[m], axis=0, weights=counts[m])
    return np.unique(means.round().clip(0, 255).astype(np.uint8), axis=0)


# ---- cleaning ----

def rgba(text):
    text = text.lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", text):
        raise ValueError(f"colour {text!r}: write #rrggbb or #rrggbbaa")
    return tuple(int(text[i:i + 2], 16) for i in range(0, len(text), 2)) + (() if len(text) == 8 else (255,))


def grow(mask, n):
    for _ in range(n):
        m = mask.copy()
        m[1:] |= mask[:-1]
        m[:-1] |= mask[1:]
        m[:, 1:] |= mask[:, :-1]
        m[:, :-1] |= mask[:, 1:]
        mask = m
    return mask


def fill_in(image, mask):
    """Pixels of `mask` diffused in from the pixels around it, then smoothed."""
    cur = image.astype(np.float64)
    known = ~mask
    while not known.all():
        total, weight = np.zeros_like(cur), np.zeros(mask.shape)
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            near, value = np.roll(known, step, axis), np.roll(cur, step, axis)
            edge = [slice(None)] * 2
            edge[axis] = 0 if step == 1 else -1
            near = near.copy()
            near[tuple(edge)] = False
            total += value * near[..., None]
            weight += near
        ready = ~known & (weight > 0)
        if not ready.any():
            break
        cur[ready] = total[ready] / weight[ready][:, None]
        known |= ready
    for _ in range(40):
        blur = (np.roll(cur, 1, 0) + np.roll(cur, -1, 0) + np.roll(cur, 1, 1) + np.roll(cur, -1, 1)) / 4
        cur[mask] = blur[mask]
    return cur.round().clip(0, 255).astype(np.uint8)


def shape(size, box, how):
    """How much of each pixel a row clears (0-1): its box, or for `quad` the part of the box inside the corners."""
    (high, wide), (x, y, w, h) = size, box
    part = np.zeros(size)
    if not how.startswith("quad:"):
        part[y:y + h, x:x + w] = 1
        return part
    corners = [tuple(float(v) for v in c.split(",")) for c in how.split("/")[1:]]
    if len(corners) < 3 or any(len(c) != 2 for c in corners):
        raise ValueError(f"clear {how!r}: write quad:#rrggbb/x,y/x,y/x,y/x,y")
    down, across = (np.mgrid[:h * 8, :w * 8] + 0.5) / 8         # 8x8 points in each pixel, inside or outside
    down, across, inside = down + y, across + x, np.zeros((h * 8, w * 8), bool)
    for (ax, ay), (bx, by) in zip(corners, corners[1:] + corners[:1]):
        if ay != by:
            inside ^= ((ay > down) != (by > down)) & (across < ax + (bx - ax) * (down - ay) / (by - ay))
    part[y:y + h, x:x + w] = inside.reshape(h, 8, w, 8).mean(axis=(1, 3))
    return part


def clean(image, original, box, how):
    x, y, w, h = box
    area = (slice(y, y + h), slice(x, x + w))
    kind, _, arg = how.partition(":")
    if kind == "none":
        return image
    out = image.copy()
    if kind == "clear":
        out[area] = 0
    elif kind == "fill":
        out[area] = rgba(arg)
    elif kind == "quad":
        colour = np.array(rgba(arg.split("/")[0]), float)
        # blended by how much of each pixel the shape covers, so its slanted sides are smooth
        out = (image + (colour - image) * shape(image.shape[:2], box, how)[..., None]).round().astype(np.uint8)
    elif kind == "col":
        out[area] = original[y:y + h, int(arg)][:, None, :]
    elif kind == "row":
        out[area] = original[int(arg), x:x + w][None, :, :]
    elif kind == "copy":
        donor, _, corner = arg.rpartition("@")
        sx, sy = (int(v) for v in corner.split(","))
        piece = (load(raw_of(donor)) if donor else original)[sy:sy + h, sx:sx + w]
        if piece.shape[:2] != (h, w):
            raise ValueError(f"copy:{arg} runs past the texture")
        out[area] = piece
    elif kind == "ramp":   # ink pixels of a face whose colour runs sideways, where a fill from around would smear
        keys, *stops = arg.split("|")
        colour, reach, *more = keys.split("/")
        off = np.sqrt(((image[area][..., :3].astype(float) - rgba(colour)[:3]) ** 2).sum(axis=2))
        near = np.zeros(image.shape[:2], bool)
        near[area] = off <= float(reach)
        mask = grow(near, int(more[0]) if more else 1)
        inside = np.zeros_like(mask)
        inside[area] = True
        mask &= inside & (near | (image[..., :3].mean(axis=2) > 120))   # growing stops at dark line art
        at, colours = zip(*((int(s.split(",")[0]), rgba(s.split(",")[1])) for s in stops))
        columns = np.stack([np.interp(np.arange(image.shape[1]), at, [c[i] for c in colours]) for i in range(4)], axis=1)
        out[mask] = np.broadcast_to(columns, image.shape).round().astype(np.uint8)[mask]
    elif kind in ("ink", "inpaint"):
        mask = np.zeros(image.shape[:2], bool)
        if kind == "inpaint":
            mask[area] = True
        else:
            colour, reach, *more = arg.split("/")
            off = np.sqrt(((image[area][..., :3].astype(float) - rgba(colour)[:3]) ** 2).sum(axis=2))
            near = np.zeros(image.shape[:2], bool)
            near[area] = (off <= float(reach)) & (image[area][..., 3] > 24)
            mask[area] = grow(near, int(more[0]) if more else 2)[area]
        out = fill_in(image, mask)
    else:
        raise ValueError(f"clear {how!r}")
    return out


# ---- letters ----

@lru_cache(None)
def font(name, size):
    path = FONTS / name
    if not path.is_file():
        raise ValueError(f"no font {name} in fonts/")
    return ImageFont.truetype(str(path), size)


def paint(mask, colour, top, bottom):
    """RGBA layer of `colour` ("#a" or "#a>#b" from row top to bottom) under a coverage mask."""
    a, _, b = colour.partition(">")
    first, last = np.array(rgba(a), float), np.array(rgba(b or a), float)
    t = np.clip((np.arange(mask.shape[0]) - top) / max(1, bottom - top), 0, 1)[:, None]
    layer = np.repeat((first + (last - first) * t)[:, None, :], mask.shape[1], axis=1)
    layer[..., 3] *= mask / 255
    return layer


def over(under, top):
    """Alpha compositing of float RGBA arrays (0-255)."""
    a, b = top[..., 3:] / 255, under[..., 3:] / 255
    alpha = a + b * (1 - a)
    rgb = (top[..., :3] * a + under[..., :3] * b * (1 - a)) / np.maximum(alpha, 1e-6)
    return np.concatenate([rgb, alpha * 255], axis=2)


def letters(text, style, room):
    """RGBA array of `text` at final size, no wider than room; raises ValueError when it cannot be."""
    size = float(style["size"])
    face = font(style["font"], round(size * SS))
    strokes = [(c, float(n)) for c, n in (s.rsplit(":", 1) for s in style.get("stroke", "").split(",") if s)]
    tracking = float(style.get("tracking", 0)) * SS
    rows = text.split("\\n")
    edge = sum(n for _, n in strokes)
    pad = round((edge + 1) * SS)
    cap = -face.getbbox("H", anchor="ls")[1]
    drop = max(0, max(face.getbbox(r or " ", anchor="ls")[3] for r in rows))
    pitch = round(float(style.get("gap", size * 1.1)) * SS)
    width = lambda r: sum(face.getlength(c) + tracking for c in r) - tracking if tracking else face.getlength(r)
    widths = [width(r) for r in rows]
    full = max(widths)
    top = max(0, max(-face.getbbox(r or " ", anchor="ls")[1] for r in rows) - cap)
    w, h = round(full) + 2 * pad, top + cap + drop + pitch * (len(rows) - 1) + 2 * pad
    ink = Image.new("L", (w, h))
    pen = ImageDraw.Draw(ink)
    around = [Image.new("L", (w, h)) for _ in strokes]
    align = style.get("align", "c")
    for i, r in enumerate(rows):
        x = pad + {"l": 0, "c": (full - widths[i]) / 2, "r": full - widths[i]}[align]
        y = pad + top + cap + i * pitch
        for part, begin in ([(r, x)] if not tracking else
                            [(c, x + sum(face.getlength(p) + tracking for p in r[:k])) for k, c in enumerate(r)]):
            pen.text((begin, y), part, fill=255, font=face, anchor="ls")
            reach = 0
            for layer, (_, n) in zip(around, strokes):
                reach += n
                ImageDraw.Draw(layer).text((begin, y), part, fill=255, font=face, anchor="ls",
                                           stroke_width=round(reach * SS), stroke_fill=255)
    squeeze = float(style.get("xscale", 1.0))
    if (need := (full / SS * squeeze + 2 * edge)) > room:
        squeeze *= (room - 2 * edge) / (need - 2 * edge)
        if squeeze < float(style.get("minx", 0.6)) - 1e-6:
            raise ValueError(f"too wide: {need:.0f} px, room for {room}; narrowest allowed "
                             f"{full / SS * float(style.get('minx', 0.6)) + 2 * edge:.0f}: {text!r}")
    small = (max(1, round(w / SS * squeeze + 2 * edge * (1 - squeeze))), max(1, round(h / SS)))
    mini = lambda m: np.array(m.resize(small, Image.LANCZOS if squeeze > 0.9 else Image.BOX), float)
    a, b = (pad + top) / SS, (h - pad - drop) / SS
    out = np.zeros((small[1], small[0], 4))
    for layer, (colour, _) in reversed(list(zip(around, strokes))):
        out = over(out, paint(mini(layer), colour, a, b))
    out = over(out, paint(mini(ink), style["fill"], a, b))
    if "shadow" in style:
        dx, dy, colour = style["shadow"].split(",")
        cast = np.zeros_like(out)
        cast[..., :] = rgba(colour)
        dx, dy = int(dx), int(dy)
        thrown = np.roll(out[..., 3], (dy, dx), (0, 1))
        for lines, step in ((thrown, dy), (thrown.T, dx)):     # what np.roll brought round from the other edge
            lines[:step if step > 0 else 0] = 0
            lines[len(lines) + step if step < 0 else len(lines):] = 0
        cast[..., 3] *= thrown / 255
        out = over(cast, out)
    return out, (a + (b - a) / 2 if len(rows) == 1 else small[1] / 2)


def place(image, art, middle, box, style):
    """Set the lettering into its box; the middle of the capitals goes to the middle of the box."""
    x, y, w, h = box
    lh, lw = art.shape[:2]
    left = {"l": x, "c": x + (w - lw) / 2, "r": x + w - lw}[style.get("align", "c")]
    top = {"t": y, "m": y + h / 2 - middle, "b": y + h - lh}[style.get("valign", "m")]
    left, top = round(left + float(style.get("dx", 0))), round(top + float(style.get("dy", 0)))
    inside = np.zeros_like(image, float)
    x0, y0, x1, y1 = max(left, x), max(top, y), min(left + lw, x + w), min(top + lh, y + h)
    lost = art[..., 3].copy()
    if x1 > x0 and y1 > y0:
        inside[y0:y1, x0:x1] = art[y0 - top:y1 - top, x0 - left:x1 - left]
        lost[y0 - top:y1 - top, x0 - left:x1 - left] = 0
    if lost.max() > 100:
        rows = np.flatnonzero(lost.max(axis=1) > 100)
        raise ValueError(f"does not fit its box: the lettering is {lw}x{lh} at {left},{top}, box {x},{y},{w},{h} "
                         f"(rows {rows[0]}-{rows[-1]} cut)")
    return over(image.astype(float), inside).round().clip(0, 255).astype(np.uint8)


# ---- rows ----

@lru_cache(None)
def styles():
    return json.loads((GFX / "styles.json").read_text(encoding="utf-8"))


def groups():
    return sorted(p for p in GFX.glob("*.tsv") if p.stem != "kept")


def rows(paths=None):
    """{texture id: [(place in the file, box, clear, text, style dict)]}"""
    out = {}
    for path in paths or groups():
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            where = f"{path.name}:{n}"
            cells = line.split("\t") + [""] * 6
            ids, box, how, text, name, options = (c.strip() for c in cells[:6])
            try:
                style = dict(styles()[name]) if text else {}
                for pair in options.split():
                    key, _, value = pair.partition("=")
                    if key not in OPTIONS:
                        raise ValueError(f"unknown option {key!r}")
                    style[key] = value
                box = tuple(int(v) for v in box.split(","))
                if len(box) != 4:
                    raise ValueError("box is x,y,w,h")
            except (ValueError, KeyError) as e:
                raise SystemExit(f"{where}: {type(e).__name__} {e}")
            for i in ids.split(","):
                out.setdefault(i.strip(), []).append((where, box, how, text, style))
    return out


def redraw(raw, labels):
    """(new bytes, [problems]) of one texture."""
    original = load(raw)
    image, bad = original.copy(), []
    h, w = original.shape[:2]
    for where, box, how, text, style in labels:       # clean everything first: neighbours may touch
        try:
            if box[0] < 0 or box[1] < 0 or box[0] + box[2] > w or box[1] + box[3] > h:
                raise ValueError(f"box runs past the {w}x{h} texture")
            image = clean(image, original, box, how)
        except ValueError as e:
            bad.append(f"{where}: {e}")
    for where, box, how, text, style in labels:
        if not text:
            continue
        try:
            image = write(image, box, text, style)
        except ValueError as e:
            bad.append(f"{where}: {e}")
    return store(raw, image), bad


def write(image, box, text, style):
    """The image with one label's lettering on it."""
    at = tuple(int(v) for v in style["at"].split(",")) if "at" in style else box
    turn = float(style.get("rotate", 0))
    art, middle = letters(text, style, at[3] if abs(turn) == 90 else at[2])
    if turn:
        art = np.array(Image.fromarray(art.round().clip(0, 255).astype(np.uint8), "RGBA")
                       .rotate(-turn, expand=True, resample=Image.BICUBIC), float)
        middle = art.shape[0] / 2
    if "mirror" not in style:
        return place(image, art, middle, at, style)
    layer = place(np.zeros_like(image), art, middle, at, style)
    layer[:, at[0]:at[0] + at[2]] = layer[:, at[0]:at[0] + at[2]][:, ::-1].copy()
    return over(image.astype(float), layer.astype(float)).round().clip(0, 255).astype(np.uint8)


def ink(size, box, text, style):
    """(x, y, w, h) of a label's letters with their outline, in a texture of `size` (height, width)."""
    alpha = write(np.zeros((*size, 4), np.uint8), box, text, style)[..., 3] > 60
    ys, xs = np.flatnonzero(alpha.any(1)), np.flatnonzero(alpha.any(0))
    return int(xs[0]), int(ys[0]), int(xs[-1] - xs[0] + 1), int(ys[-1] - ys[0] + 1)


def _job(key, labels):
    return redraw(raw_of(key), labels)


def redraws(todo):
    """{texture id: (new bytes, [problems])}, drawn in parallel. Good ones are kept in work/gfx/cache under a hash of
    everything they depend on: this code, the fonts, the originals (their ids are hashes) and the rows."""
    code = hashlib.sha1()
    for path in [Path(__file__), Path(art2.__file__), *sorted(FONTS.glob("*.ttf"))]:
        code.update(path.read_bytes())
    cache = WORK / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    out, files = {}, {}
    for key, labels in todo.items():
        # the place in the file (label[0]) is only for messages
        rest = json.dumps([key, code.hexdigest(), [label[1:] for label in labels]], sort_keys=True)
        files[key] = cache / f"{key}-{hashlib.sha1(rest.encode()).hexdigest()[:16]}.art2"
        if files[key].exists():
            out[key] = files[key].read_bytes(), []
    left = [key for key in todo if key not in out]
    for key in {*left, *(d for k in left for label in todo[k] for d in DONOR.findall(label[2]))}:
        raw_of(key)                                # extracts once, here, and not in every worker
    if left:
        with ProcessPoolExecutor(max(1, min(8, (os.cpu_count() or 2) // 2))) as pool:
            for key, (new, bad) in zip(left, pool.map(_job, left, [todo[k] for k in left])):
                out[key] = new, bad
                if not bad:
                    for old in cache.glob(f"{key}-*.art2"):
                        old.unlink()
                    part = files[key].with_suffix(f".{os.getpid()}")
                    part.write_bytes(new)
                    part.replace(files[key])
    return out


def editor():
    """edit(archive, path, leaf) for build.py: every copy of a redrawn texture, also inside STCM2L data blocks."""
    todo, done = rows(), set()
    drawn = redraws(todo)
    if bad := [b for _, problems in drawn.values() for b in problems]:
        raise SystemExit("graphics:\n  " + "\n  ".join(bad))

    def new(raw):
        key = ident(raw)
        if key not in todo:
            return None
        done.add(key)
        return drawn[key][0]

    def edit(_name, _path, leaf):
        if leaf[:4] == b"ART2":
            return new(leaf)
        if leaf[:6] != b"STCM2L" or b"ART2" not in leaf:
            return None
        out, at = None, leaf.find(b"ART2")
        while at >= 0:
            try:
                size = length(leaf[at:at + 32])
            except struct.error:
                break
            if at + size <= len(leaf) and (art := new(leaf[at:at + size])):
                out = out or bytearray(leaf)
                out[at:at + size] = art
            at = leaf.find(b"ART2", at + 4)
        return bytes(out) if out else None

    return edit, todo, done


# ---- command line ----

def survey():
    """{id: "archive Japanese"} of the phase-1 survey."""
    out = {}
    for path in SURVEY:
        for line in path.read_text(encoding="utf-8").splitlines():
            cells = line.split("\t")
            if len(cells) >= 3 and not line.startswith("#"):
                out.update({i.strip(): f"{cells[0]} {cells[2]}" for i in cells[1].split(",")})
    return out


def kept():
    path = GFX / "kept.tsv"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    pairs = [line.split("\t") for line in lines if line and not line.startswith("#")]
    return {i.strip(): why for ids, why in pairs for i in ids.split(",")}


@lru_cache(None)
def raw_of(key):
    """The original texture, from the cache in work/gfx/raw or, the first time, from the dump."""
    path = WORK / "raw" / f"{key}.art2"
    if not path.exists():
        extract()
    if not path.exists():
        raise SystemExit(f"{key}: no texture with this id in the archives of the survey")
    return path.read_bytes()


def extract():
    import build
    import containers
    import iso9660
    import uni
    want, seen = set(survey()) | set(DONOR.findall("\n".join(p.read_text(encoding="utf-8") for p in groups()))), set()
    archives = {v.split()[0] for v in survey().values()}
    (WORK / "raw").mkdir(parents=True, exist_ok=True)
    with open(build.ROM, "rb") as f:
        for path, lba, size, _ in iso9660.listing(f):
            if not path.endswith(".uni") or Path(path).stem not in archives:
                continue
            f.seek(lba * 2048)
            for blob in uni.split(f.read(size)).values():
                for _, leaf in containers.leaves(blob):
                    if leaf[:4] == b"ART2" and (key := ident(leaf)) in want and key not in seen:
                        (WORK / "raw" / f"{key}.art2").write_bytes(leaf)
                        seen.add(key)
    print(f"{len(seen)} of {len(want)} textures in {WORK / 'raw'}")
    if left := sorted(want - seen):
        sys.exit(f"not found: {left}")


def cuts(key, labels, far=90, near=60):
    """{box: pixels}: original ink just outside every cleared box that goes on from ink cleared inside this one, so
    either a stroke the box missed or art that touches the lettering (a frame, a shade)."""
    original = load(raw_of(key))
    image, covered, out = original.copy(), np.zeros(original.shape[:2], bool), {}
    boxes = [label[1] for label in labels if label[2] != "none"]
    for _, box, how, *_ in labels:
        image = clean(image, original, box, how)
    for x, y, w, h in boxes:
        covered[y:y + h, x:x + w] = True
    alpha = lambda a: np.concatenate([a[..., :3] * (a[..., 3:] / 255), a[..., 3:]], axis=2)     # colour as it shows
    old, new = alpha(original.astype(float)), alpha(image.astype(float))
    gone, found = covered & (np.abs(old - new).max(axis=2) > far), np.zeros_like(covered)
    high, wide = covered.shape
    for dy, dx in ((a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b):
        here = slice(max(0, dy), high + min(0, dy)), slice(max(0, dx), wide + min(0, dx))
        inside = slice(max(0, -dy), high + min(0, -dy)), slice(max(0, -dx), wide + min(0, -dx))
        found[here] |= (~covered[here] & gone[inside] & (np.abs(old[here] - old[inside]).max(axis=2) < near)
                        & (np.abs(old[here] - new[inside]).max(axis=2) > far))
    for y, x in np.argwhere(found):
        box = next(b for b in boxes if b[0] - 1 <= x <= b[0] + b[2] and b[1] - 1 <= y <= b[1] + b[3])
        out[box] = out.get(box, 0) + 1
    return out


def edges(accept):
    """Every cut of cuts() must be in the list of the ones somebody has looked at; `accept` writes that list."""
    path, todo = GFX.parent / "docs/re/graphics_edges_ok.tsv", rows()
    for key in {*todo, *(d for labels in todo.values() for label in labels for d in DONOR.findall(label[2]))}:
        raw_of(key)
    with ProcessPoolExecutor(max(1, min(8, (os.cpu_count() or 2) // 2))) as pool:
        found = dict(zip(todo, pool.map(cuts, todo, todo.values(), chunksize=4)))
    now = [f"{key}\t{','.join(map(str, box))}\t{n}" for key in sorted(found) for box, n in sorted(found[key].items())]
    if accept:
        path.write_text("# Box edges where art touches the lettering, looked at in the redraw (`gfx.py edges`): "
                        "texture<TAB>box<TAB>pixels\n" + "".join(f"{line}\n" for line in now), encoding="utf-8",
                        newline="\n")
    seen = set(path.read_text(encoding="utf-8").splitlines()) if path.exists() else set()
    fresh = [line for line in now if line not in seen]
    print("\n".join(fresh + [f"{len(now)} box edges cut ink, {len(fresh)} not looked at"]))
    return not fresh


def board(image):
    """RGBA array on a checkerboard, so white, black and transparent all show."""
    h, w = image.shape[:2]
    y, x = np.mgrid[:h, :w]
    ground = np.where(((x // 8 + y // 8) % 2)[..., None], (86, 120, 100, 255), (104, 140, 118, 255)).astype(float)
    return Image.fromarray(over(ground, image.astype(float)).round().astype(np.uint8), "RGBA").convert("RGB")


def crop_zoom(picture, crop, zoom):
    if crop:
        x, y, w, h = crop
        picture = picture.crop((x, y, x + w, y + h))
    return picture.resize((picture.width * zoom, picture.height * zoom), Image.NEAREST)


def blobs(image, join=3):
    """Boxes of separate pieces of ink on a transparent texture; pieces closer than `join` pixels are one."""
    todo = grow(image[..., 3] > 24, join // 2 + 1)
    out = []
    while todo.any():
        seed = np.zeros_like(todo)
        seed[tuple(np.argwhere(todo)[0])] = True
        size = 0
        while seed.sum() != size:
            size = seed.sum()
            for _ in range(8):
                seed = grow(seed, 1) & todo
        todo &= ~seed
        ys, xs = np.nonzero(seed & (image[..., 3] > 24))
        if len(ys):
            out.append((int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)))
    return sorted(out, key=lambda b: (b[1] // 8, b[0]))


def show(key, crop, zoom, find):
    image = load(raw_of(key))
    picture = crop_zoom(board(image), crop, zoom)
    x0, y0 = crop[:2] if crop else (0, 0)
    sheet = Image.new("RGB", (picture.width + 28, picture.height + 14), "black")
    sheet.paste(picture, (28, 14))
    pen = ImageDraw.Draw(sheet)
    step = max(10, 40 // zoom // 10 * 10)
    for v in range(-x0 % step, picture.width // zoom, step):
        pen.line((28 + v * zoom, 10, 28 + v * zoom, 14), fill="yellow")
        pen.text((28 + v * zoom, 0), str(x0 + v), fill="yellow")
    for v in range(-y0 % step, picture.height // zoom, step):
        pen.line((22, 14 + v * zoom, 28, 14 + v * zoom), fill="yellow")
        pen.text((0, 9 + v * zoom), str(y0 + v), fill="yellow")
    if find:
        for i, (x, y, w, h) in enumerate(blobs(image)):
            a, b = 28 + (x - x0) * zoom, 14 + (y - y0) * zoom
            pen.rectangle((a, b, a + w * zoom, b + h * zoom), outline="red")
            print(f"{i}\t{x},{y},{w},{h}")
    WORK.joinpath("out").mkdir(parents=True, exist_ok=True)
    path = WORK / "out" / f"show_{key}.png"
    sheet.save(path)
    print(path, f"{image.shape[1]}x{image.shape[0]}")


def render(names, crop, zoom):
    todo = rows()
    chosen = {}
    for name in names:
        if (GFX / f"{name}.tsv").exists():
            chosen[name] = list(rows([GFX / f"{name}.tsv"]))
        elif name in todo:
            chosen[name] = [name]
        else:
            sys.exit(f"{name}: no such group or redrawn texture")
    failed = 0
    WORK.joinpath("out").mkdir(parents=True, exist_ok=True)
    for name, keys in chosen.items():
        pairs = []
        for key in keys:
            raw = raw_of(key)
            new, bad = redraw(raw, todo[key])
            failed += len(bad)
            for b in bad:
                print(b)
            pairs.append((key, *(crop_zoom(board(load(r)), crop, zoom) for r in (raw, new))))
        page, x, y, tall, n = [], 0, 0, 0, 0

        def flush():
            nonlocal page, n
            if page:
                sheet = Image.new("RGB", (max(a + p.width for p, a, _, _ in page),
                                          max(b + p.height for p, _, b, _ in page)), "black")
                for p, a, b, label in page:
                    sheet.paste(p, (a, b))
                    if label:
                        ImageDraw.Draw(sheet).text((a, b - 12), label, fill="yellow")
                path = WORK / "out" / f"{name}_{n}.png"
                sheet.save(path)
                print(path, f"{sheet.width}x{sheet.height}")
                page, n = [], n + 1
        for key, old, new in pairs:
            wide = old.width * 2 + 10
            if x and x + wide > 1400:
                x, y, tall = 0, y + tall, 0
            if y and y + old.height + 14 > 1400:
                flush()
                x = y = tall = 0
            page += [(old, x, y + 12, key), (new, x + old.width + 4, y + 12, "")]
            x += wide
            tall = max(tall, old.height + 16)
        flush()
    sys.exit(bool(failed))


def check(names):
    paths = [GFX / f"{n}.tsv" for n in names] or groups()
    todo, bad = rows(paths), []
    for _, problems in redraws(todo).values():
        bad += problems
    if not names:
        want, stay = survey(), kept()
        bad += [f"{i}: in gfx/ but not in the survey" for i in {*todo, *stay} - set(want)]
        bad += [f"{i}: redrawn and in kept.tsv" for i in set(todo) & set(stay)]
        bad += [f"{i}: neither redrawn nor in gfx/kept.tsv: {want[i][:80]}" for i in want if i not in todo and i not in stay]
        bad += [f"{i}: kept.tsv gives no reason" for i, why in stay.items() if not why.strip()]
        print(f"{len(want)} textures with Japanese: {len(todo)} redrawn, {len(stay)} kept")
    print("\n".join(bad) if bad else "graphics OK")
    return not bad


def main(argv):
    def take(flag, default=None):
        if flag not in argv:
            return default
        at = argv.index(flag)
        value = argv[at + 1]
        del argv[at:at + 2]
        return value
    crop = take("--crop")
    crop = tuple(int(v) for v in crop.split(",")) if crop else None
    zoom = int(take("--zoom", 0))
    command = argv.pop(0) if argv else ""
    if command == "extract":
        extract()
    elif command == "show" and argv:
        find = "--blobs" in argv
        show(argv[0], crop, zoom or 2, find)
    elif command == "render" and argv:
        render(argv, crop, zoom or 1)
    elif command == "check":
        sys.exit(not check(argv))
    elif command == "edges":
        sys.exit(not edges("--accept" in argv))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

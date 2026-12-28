"""The movies with the English of movies/ drawn where the Japanese was (docs/decisions.md D18).

    python -X utf8 tools/movies.py build [NAME ...]      work/movies/<hash>.pmf (cached; build.py takes them from here)
    python -X utf8 tools/movies.py sheet NAME OUT.png T [T ...]   frames at T seconds, original left, English right
    python -X utf8 tools/movies.py strip OUT.png          the staff roll in Japanese beside English, as one long picture
    python -X utf8 tools/movies.py check [ISO] [--fresh]  every movie (those in ISO, else the built ones) keeps its
                                                          size, packs and audio, and its pictures are the English ones;
                                                          one that passed with the same inputs is skipped, unless --fresh

A movie is a 0x800 byte PSMF header and MPEG-PS packs of 2048 bytes: H.264 Main@2.1, 480x272, 29.97 fps, in groups of
pictures that open with an index packet (0xBF), and ATRAC3plus audio. Only the groups with a changed frame are encoded
again; their data goes into the same packs, so a movie keeps its size and place and every other pack keeps its bytes.
(Container code from the weiss-schwarz-portable-second-turn-en project, after opmovie.py of seitokai-no-ichizon-lv-2.)

Three kinds of text:
- captions, bubbles, the song card and the copyright card stand still: the Japanese is found in a frame where it shows
  whole, painted out wherever it shows, and the English is drawn as strongly as the Japanese was (fades);
- name plates and the burst bubble slide in: the same, at the place each frame's text is found;
- the staff roll scrolls one pixel a frame: the whole roll is read off the frames as one long picture, painted out,
  and the English roll is drawn in its place, line by line at the heights of the Japanese."""
import hashlib
import re
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DISC = ROOT / "work/disc/PSP_GAME/USRDIR/Data/Movie"
ROM = ROOT / "rom/Motto Nuga Cel.iso"
ON_DISC = "/PSP_GAME/USRDIR/Data/Movie/{}.pmf"
CACHE = ROOT / "work/movies"
NAMES = ("0002", "0003", "0004", "0005")
FONT = ROOT / "fonts/MPLUSRounded1c-ExtraBold.ttf"
ROLL_FONT = ROOT / "fonts/MPLUSRounded1c-Bold.ttf"
HDR, PACK, W, H, FPS = 0x800, 2048, 480, 272, "30000/1001"
RATE = 30000 / 1001
PTS_FRAMES = (16, 32, 48)
X264 = ("profile=main:level=2.1:ref=1:bframes=0:keyint=600:min-keyint=600:scenecut=0:aud=1:nal-hrd=vbr:pic-struct=1"
        ":no-8x8dct=1:weightp=0:colorprim=smpte170m:transfer=smpte170m:colormatrix=smpte170m:threads=1")


# ---- container

def pts_of(b):
    return ((b[0] >> 1) & 7) << 30 | b[1] << 22 | (b[2] >> 1) << 15 | b[3] << 7 | b[4] >> 1


def ts(prefix, v):
    """5-byte PES timestamp with the 4-bit prefix (3 = PTS of a PTS+DTS pair, 1 = its DTS)."""
    return bytes([prefix << 4 | ((v >> 30) & 7) << 1 | 1, (v >> 22) & 0xFF, ((v >> 15) & 0x7F) << 1 | 1,
                  (v >> 7) & 0xFF, (v & 0x7F) << 1 | 1])


def packs(pmf):
    """[(pack, [(stream id, offset, length with its 6-byte start, offset of the payload)])]."""
    out = []
    for at in range(HDR, len(pmf), PACK):
        pk = pmf[at:at + PACK]
        if pk[:4] != b"\0\0\1\xba":
            raise ValueError(f"no pack at {at:X}")
        o, items = 14 + (pk[13] & 7), []
        while o < PACK:
            n = struct.unpack_from(">H", pk, o + 4)[0]
            items.append((pk[o + 3], o, 6 + n, o + 9 + pk[o + 8] if pk[o + 3] in (0xE0, 0xBD) else o + 6))
            o += 6 + n
        out.append((pk, items))
    return out


def video(pk):
    return b"".join(p[pay:o + n] for p, items in pk for sid, o, n, pay in items if sid == 0xE0)


def access_units(es):
    """The stream split at its access unit delimiters."""
    at = [m.start() for m in re.finditer(b"\0\0\0\1\x09", es)]
    return [es[a:b] for a, b in zip(at, at[1:] + [len(es)])]


def gops(pk):
    """[(first pack, end, frames)] of the groups of pictures."""
    at = [p for p, (_, items) in enumerate(pk) if any(s == 0xBF for s, *_ in items)]
    out = []
    for a, b in zip(at, at[1:] + [len(pk)]):
        pay = next(pay for s, _, _, pay in pk[a][1] if s == 0xBF)
        out.append((a, b, struct.unpack_from(">H", pk[a][0], pay + 16)[0]))
    return out


def pad(n, raw):
    """A padding packet of n bytes that ends a pack; its body keeps the original's bytes, so a patch need not carry any."""
    return b"\0\0\1\xbe" + struct.pack(">H", n - 6) + raw[PACK - n + 6:]


def refill(old, units):
    """The packs of a GOP with other access units, or None when they do not fit. Audio packs keep their bytes."""
    es, ends = b"".join(units), np.cumsum([len(u) for u in units])
    pos, last, new, carried = 0, 0, [], []
    for p, (raw, items) in enumerate(old):
        sids = [s for s, *_ in items]
        if 0xBD in sids:
            new.append(raw)
            carried.append(0)
            continue
        head, pre = raw[:14 + (raw[13] & 7)], b""
        if p == 0:                              # system header, index, first frame with its time
            o, pay = next((o, pay) for s, o, _, pay in items if s == 0xE0)
            pre, pes, first = raw[len(head):o], bytearray(raw[o:pay]), pts_of(raw[o + 9:o + 14])
        else:
            pes = bytearray(b"\0\0\1\xe0\0\0\x81\0\0")
            full = PACK - len(head) - len(pes)
            starts = [j for j in range(1, len(ends)) if pos <= ends[j - 1] < pos + full]
            goal = next((t for t in PTS_FRAMES if t > last), None)
            k = starts[0] if starts and goal is not None and starts[0] >= goal else None
            if k is not None and ends[k - 1] < pos + full - 10:
                pes = bytearray(b"\0\0\1\xe0\0\0\x81\xc0\x0a") + ts(3, first + 3003 * k) + ts(1, first + 3003 * (k - 1))
                last = k
            elif k is not None:                 # it would start where the time goes: push it into the next pack
                n = int(pos + full - ends[k - 1])
                pes = bytearray(b"\0\0\1\xe0\0\0\x81\0") + bytes([n]) + b"\xff" * n
        room = PACK - len(head) - len(pre) - len(pes)
        take = min(room, len(es) - pos)
        if take <= 0 and p:
            new.append(head + pad(PACK - len(head), raw))
            carried.append(0)
            continue
        if 0 < room - take < 6:                 # too small for a padding packet
            pes[8] += room - take
            pes += b"\xff" * (room - take)
        struct.pack_into(">H", pes, 4, len(pes) - 6 + take)
        packet = head + pre + bytes(pes) + es[pos:pos + take]
        new.append(packet + (pad(PACK - len(packet), raw) if len(packet) < PACK else b""))
        pos += take
        carried.append(take)
    if pos < len(es):
        return None
    done = np.cumsum(carried)
    index = b"\1\xe0" + struct.pack(">4H", *(int(np.searchsorted(done, ends[k])) if k < len(ends) else 0 for k in range(4)))
    index += b"\0" * 4 + struct.pack(">HH", 2 + 4 * len(units), len(units))
    index += b"".join(struct.pack(">HH", 0x80, len(u)) for u in units)
    o = new[0].index(b"\0\0\1\xbf")
    if struct.unpack_from(">H", new[0], o + 4)[0] != len(index):
        raise ValueError("index of another length")
    new[0] = new[0][:o + 6] + index + new[0][o + 6 + len(index):]
    return b"".join(new)


# ---- video

def original(name):
    path = DISC / f"{name}.pmf"
    if path.is_file():
        return path.read_bytes()
    import iso9660
    with open(ROM, "rb") as f:
        lba, size = next((lba, size) for p, lba, size, _ in iso9660.listing(f) if p == ON_DISC.format(name))
        f.seek(lba * 2048)
        return f.read(size)


def decode(pmf):
    # One roll is 1.1 GiB of RGB. The credits renderer needs both rolls at once.
    # Keep the backing files alive through their mappings instead of buffering
    # ffmpeg's entire output (and a second copy of it on Windows) in memory.
    with tempfile.TemporaryFile() as raw:
        subprocess.run(["ffmpeg", "-v", "error", "-f", "mpeg", "-i", "-", "-an", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], input=pmf[HDR:], stdout=raw, check=True)
        return np.asarray(np.memmap(raw, dtype=np.uint8, mode="r")).reshape(-1, H, W, 3)


def drop_version(unit):
    """An access unit without x264's version string (SEI type 5)."""
    at = [m.start() - (m.start() > 0 and unit[m.start() - 1] == 0) for m in re.finditer(b"\0\0\1", unit)]
    parts = [unit[a:b] for a, b in zip(at, at[1:] + [len(unit)])]
    return b"".join(p for p in parts if not (p.lstrip(b"\0")[1] & 31 == 6 and p.lstrip(b"\0")[2] == 5))


def encode(frames, crf):
    """Access units of the frames as one GOP."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "v.264"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", FPS,
                        "-i", "-", "-vf", "scale=out_color_matrix=bt601:out_range=tv", "-pix_fmt", "yuv420p", "-c:v",
                        "libx264", "-preset", "slower", "-crf", str(crf), "-maxrate", "2000k",
                        "-bufsize", "2000k", "-x264-params", X264, "-f", "h264", str(out)],
                       input=np.ascontiguousarray(frames).tobytes(), check=True)
        units = [drop_version(u) for u in access_units(out.read_bytes())]
    if len(units) != len(frames):
        raise ValueError(f"{len(units)} access units for {len(frames)} frames")
    return units


def fit_gop(job):
    pk, frames = job
    for crf in range(16, 45):
        if data := refill(pk, encode(frames, crf)):
            return data, crf
    raise ValueError("a GOP does not fit its packs")


def convert(pmf, new, changed):
    """The movie with the frames `new`, the same size; only GOPs with a changed frame are written again."""
    pk = packs(pmf)
    jobs, at = [], 0
    for a, b, n in gops(pk):
        if changed[at:at + n].any():
            jobs.append((a, b, pk[a:b], new[at:at + n]))
        at += n
    out = bytearray(pmf)
    with ThreadPoolExecutor(3) as pool:
        for (a, b, *_), (data, _) in zip(jobs, pool.map(fit_gop, [(j[2], j[3]) for j in jobs])):
            out[HDR + a * PACK:HDR + b * PACK] = data
    return bytes(out)


# ---- text

def label(text, size, fill, edge=None, width=0, font=FONT, limit=None):
    """RGBA picture of one line, its outline included; narrowed to `limit` pixels when longer."""
    face = ImageFont.truetype(str(font), size)
    box = face.getbbox(text, stroke_width=width)
    line = face.getbbox("Hg", stroke_width=width)
    im = Image.new("RGBA", (box[2] - box[0] + 2, line[3] - line[1] + 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((1 - box[0], 1 - line[1]), text, font=face, fill=fill + (255,),
                            stroke_width=width, stroke_fill=None if edge is None else edge + (255,))
    if limit and im.width > limit:
        im = im.resize((limit, im.height), Image.LANCZOS)
    return np.array(im).astype(np.float32)


def lay(layer, text, x, y, anchor="c"):
    """Draw picture `text` into the RGBA layer: anchor c = (x, y) is its middle, l = its left middle."""
    h, w = text.shape[:2]
    x0 = round(x - w / 2) if anchor == "c" else round(x)
    y0 = round(y - h / 2)
    cx0, cy0 = max(x0, 0), max(y0, 0)
    cx1, cy1 = min(x0 + w, W), min(y0 + h, H)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    src = text[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
    dst = layer[cy0:cy1, cx0:cx1]
    a = src[..., 3:] / 255
    dst[..., :3] = src[..., :3] * a + dst[..., :3] * (1 - a)
    dst[..., 3:] = 255 * (a + dst[..., 3:] / 255 * (1 - a))


def over(frame, layer, alpha=1.0, shift=(0, 0), blur=0):
    """The frame with the RGBA layer on it, moved by `shift` and smeared sideways over `blur` pixels."""
    if shift != (0, 0):
        layer = cv2.warpAffine(layer, np.float32([[1, 0, shift[0]], [0, 1, shift[1]]]), (W, H))
    if blur > 2:
        pre = layer.copy()
        pre[..., :3] *= pre[..., 3:] / 255
        pre = cv2.blur(pre, (int(blur), 1))
        pre[..., :3] /= np.maximum(pre[..., 3:] / 255, 1e-3)
        layer = pre
    a = layer[..., 3:] / 255 * alpha
    return np.clip(np.rint(layer[..., :3] * a + frame * (1 - a)), 0, 255).astype(np.uint8)


# ---- still and sliding text

WHITE, BLACK, TEAL, INK = (255, 255, 255), (12, 12, 12), (60, 170, 185), (25, 22, 20)
BLUE = (60, 130, 200)


def rows(name):
    return [line.split("\t") for line in (ROOT / "movies" / f"{name}.tsv").read_text(encoding="utf-8").splitlines()
            if line and not line.startswith("#")]


def core(frame, rect, kind):
    """The letters themselves in `rect` of a frame."""
    x0, y0, x1, y1 = rect
    part = frame[y0:y1, x0:x1].astype(np.int16)
    out = np.zeros((H, W), np.uint8)
    if kind == "outline":           # white with a black edge
        near_black = cv2.dilate((part.max(2) < 70).astype(np.uint8), np.ones((7, 7), np.uint8))
        out[y0:y1, x0:x1] = (part.min(2) > 150) & (near_black > 0)
    elif kind == "white":
        out[y0:y1, x0:x1] = part.min(2) > 225
    elif kind == "dark":
        out[y0:y1, x0:x1] = part.max(2) < 120
    elif kind == "card":            # white with a blue edge
        blue = (part[..., 2] - part[..., 0] > 55).astype(np.uint8)
        near = cv2.dilate(blue, np.ones((5, 5), np.uint8))
        out[y0:y1, x0:x1] = (blue > 0) | ((part.min(2) > 225) & (near > 0))
    return out


GROW = {"outline": 9,"white": 9, "dark": 3, "card": 5}


BEIGE, PINK = (213, 202, 166), (236, 190, 181)      # the fills of 0003's speech bubbles and burst bubble


def bubble(frame, colour, size=None):
    """(mask, right edge, top, (width, height)) of the bubble of fill `colour`, holes filled, or None. `size`: the
    bubble's own, so that only a whole one, or one coming in from the left, counts."""
    near = (np.abs(frame.astype(np.int16) - colour).max(2) < 28).astype(np.uint8)
    near = cv2.morphologyEx(near, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(near)
    for i in sorted(range(1, count), key=lambda i: -stats[i, cv2.CC_STAT_AREA]):
        x, y, w, h, area = (int(v) for v in stats[i])
        if area < 1500:
            break
        if size and not (h >= 0.75 * size[1] and (w >= 0.9 * size[0] or x <= 2)):
            continue
        outline, _ = cv2.findContours((labels == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        mask = np.zeros((H, W), np.uint8)
        cv2.drawContours(mask, outline, -1, 1, cv2.FILLED)
        return mask, x + w, y, (w, h)


class Fixed:
    """Text of 0003: the frames it is in, first and last, are set by hand, so that no two lines at one place share a
    frame and no frame of a fade keeps the Japanese. The Japanese is painted out in every one of them; only how
    strong the English is comes from measuring the frame."""

    def __init__(self, frames, ref, rect, draw, behind=(), glitch=()):
        self.first, self.last = frames
        self.ref, self.rect, self.draw = ref, rect, draw
        self.behind, self.glitch = behind, glitch       # bubbles [(first, last, colour)] in front of this text

    def cover(self, frame, i):
        """The bubbles that lie over this text in frame i."""
        out = np.zeros((H, W), np.uint8)
        for first, last, colour in self.behind:
            if first <= i <= last and (found := bubble(frame, colour)):
                out |= found[0]
        return cv2.dilate(out, np.ones((5, 5), np.uint8)) > 0


class Caption(Fixed):
    """A white caption with a black edge at the foot of the picture."""

    def japanese(self, frames):
        """(frame number, the letters' pixels, the area to paint out around them) of every frame the line is in."""
        letters = core(frames[self.ref], self.rect, "outline")
        mask = cv2.dilate(letters, np.ones((GROW["outline"],) * 2, np.uint8))
        for i in range(self.first, self.last + 1):
            if i not in self.glitch:
                yield i, (letters > 0) & ~self.cover(frames[i], i), mask

    def apply(self, frames, new, changed):
        letters = core(frames[self.ref], self.rect, "outline")
        mask = cv2.dilate(letters, np.ones((GROW["outline"],) * 2, np.uint8))
        if not letters.sum():
            raise ValueError(f"no letters at frame {self.ref} in {self.rect}")
        key = letters > 0
        layer = np.zeros((H, W, 4), np.float32)
        self.draw(layer)

        def detail(frame):
            return frame.astype(np.float32) - cv2.inpaint(frame, mask, 3, cv2.INPAINT_TELEA)

        want = detail(frames[self.ref])
        alpha = 0.0
        for i in range(self.first, self.last + 1):
            covered = self.cover(frames[i], i)
            seen = key & ~covered
            if seen.sum() > 100 and i not in self.glitch:     # else: as strong as the frame before
                share = float((detail(frames[i])[seen] * want[seen]).sum() / (want[seen] ** 2).sum())
                alpha = min(max(share, 0.0), 1.0)
            erase = mask
            if i in self.glitch:        # the picture tears and the letters jump: the whole line goes
                x0, y0, x1, y1 = self.rect
                erase = mask.copy()
                erase[y0:y1, x0:x1] = 1
            clean = cv2.inpaint(new[i].copy(), erase | covered.astype(np.uint8), 3, cv2.INPAINT_TELEA)
            drawn = over(clean, layer, alpha)
            if covered.any():
                # the bubbles are a little see-through: inside one, paint out the Japanese from the bubble's own
                # colour (nothing from outside it). The English stays out of it: its upper line would touch the bubble's
                inner = cv2.erode(covered.astype(np.uint8), np.ones((7, 7), np.uint8))
                flat = np.where(covered[..., None], new[i], np.median(frames[i][covered], axis=0).astype(np.uint8))
                under = cv2.inpaint(flat, erase & inner, 3, cv2.INPAINT_TELEA)
                drawn = np.where(inner[..., None] > 0, under, np.where(covered[..., None], new[i], drawn))
            new[i] = drawn
            changed[i] = True


class Bubble(Fixed):
    """Dark text on a bubble that comes in from the left, stands and fades: it moves as the bubble's edge does."""

    def __init__(self, frames, ref, rect, draw, colour):
        super().__init__(frames, ref, rect, draw)
        self.colour = colour

    def places(self, frames):
        """{frame: (dx, dy)} from where the bubble's edge is (it comes in level). A faded bubble is not found: the
        text stays where it was last; before the first one found it moves on as between the first two."""
        home = bubble(frames[self.ref], self.colour)
        found = {}
        for i in range(self.first, self.last + 1):
            if at := bubble(frames[i], self.colour, home[3]):
                found[i] = at[1] - home[1], 0
        first, second = sorted(found)[:2]
        step = found[second][0] - found[first][0]
        seen = {i: at for i, near in found.items() if (at := self.lettering(frames, i, near))}
        out, last = {}, None
        for i in range(self.first, self.last + 1):
            if i in found:
                out[i] = last = seen.get(i, found[i])
            elif i < first:
                out[i] = found[first][0] - step * (first - i), 0
            else:
                out[i] = last
        for i in range(min(seen) - 1, self.first - 1, -1):     # coming in, mostly off the picture: as high as next
            out[i] = out[i][0], out[i + 1][1]
        return out

    def lettering(self, frames, i, near):
        """Where the letters themselves are, within 40 pixels of where the bubble puts them (the burst bubble's edge
        shakes while its text does not), or None."""
        x0, y0, x1, y1 = self.rect
        tpl = core(frames[self.ref], self.rect, "dark")[y0:y1, x0:x1].astype(np.float32)
        ys, xs = np.nonzero(tpl)
        tpl = tpl[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        x0, y0 = x0 + int(xs.min()), y0 + int(ys.min())
        pad, reach = W, 40
        dark = np.pad(core(frames[i], (0, 0, W, H), "dark").astype(np.float32), ((0, 0), (pad, pad)))
        left, top = x0 + near[0] - reach + pad, y0 + near[1] - reach
        if left < 0 or top < 0:
            return None
        window = dark[top:top + tpl.shape[0] + 2 * reach, left:left + tpl.shape[1] + 2 * reach]
        if window.shape[0] < tpl.shape[0] or window.shape[1] < tpl.shape[1]:
            return None
        _, score, _, (x, y) = cv2.minMaxLoc(np.nan_to_num(cv2.matchTemplate(window, tpl, cv2.TM_CCOEFF_NORMED),
                                                          posinf=0, neginf=0))
        return (near[0] + x - reach, near[1] + y - reach) if score > 0.5 else None

    def japanese(self, frames):
        letters = core(frames[self.ref], self.rect, "dark")
        mask = cv2.dilate(letters, np.ones((GROW["dark"],) * 2, np.uint8))
        for i, (dx, dy) in self.places(frames).items():
            move = np.float32([[1, 0, dx], [0, 1, dy]])
            key, m = (cv2.warpAffine(a, move, (W, H), flags=cv2.INTER_NEAREST) for a in (letters, mask))
            yield i, key > 0, m

    def apply(self, frames, new, changed):
        letters = core(frames[self.ref], self.rect, "dark")
        x0, y0, x1, y1 = self.rect
        faint = np.zeros((H, W), np.uint8)      # the soft edges of the letters too
        faint[y0:y1, x0:x1] = frames[self.ref][y0:y1, x0:x1].max(2) < 185
        mask = cv2.dilate(faint, np.ones((5, 5), np.uint8))
        if not letters.sum():
            raise ValueError(f"no letters at frame {self.ref} in {self.rect}")
        ring = cv2.dilate(letters, np.ones((9, 9), np.uint8)) & ~cv2.dilate(letters, np.ones((3, 3), np.uint8)) & 1
        layer = np.zeros((H, W, 4), np.float32)
        self.draw(layer)

        def contrast(i, dx, dy):
            move = np.float32([[1, 0, dx], [0, 1, dy]])
            ink, around = (cv2.warpAffine(m, move, (W, H), flags=cv2.INTER_NEAREST) > 0 for m in (letters, ring))
            if ink.sum() < 8:
                return None
            grey = cv2.cvtColor(frames[i], cv2.COLOR_RGB2GRAY)
            return float(np.median(grey[around])) - float(grey[ink].mean())

        full = contrast(self.ref, 0, 0)
        for i, (dx, dy) in self.places(frames).items():
            move = np.float32([[1, 0, dx], [0, 1, dy]])
            m = cv2.warpAffine(mask, move, (W, H), flags=cv2.INTER_NEAREST)
            if not m.any():
                continue
            now = contrast(i, dx, dy)
            alpha = 1.0 if now is None else min(max(now / full, 0.0), 1.0)
            clean = cv2.inpaint(new[i].copy(), m, 3, cv2.INPAINT_TELEA)
            new[i] = over(clean, layer, alpha, (dx, dy))
            changed[i] = True


class Text:
    """One stretch of text: where the Japanese is in frame `ref` and what replaces it."""

    def __init__(self, t0, t1, ref, rect, kind, draw, slides=False):
        self.t0, self.t1, self.ref, self.rect, self.kind = t0, t1, ref, rect, kind
        self.draw, self.slides = draw, slides

    def apply(self, frames, new, changed):
        ref = round(self.ref * RATE)
        letters = core(frames[ref], self.rect, self.kind)
        mask = cv2.dilate(letters, np.ones((GROW[self.kind],) * 2, np.uint8))
        if not letters.sum():
            raise ValueError(f"no letters at {self.ref} s in {self.rect}")
        layer = np.zeros((H, W, 4), np.float32)
        self.draw(layer)
        places = self.track(frames, ref) if self.slides else {
            i: (0, 0) for i in range(max(round((self.t0 - 0.7) * RATE), 0),
                                     min(round((self.t1 + 0.7) * RATE), len(frames)))}
        key = letters > 0

        def detail(frame, m):
            return frame.astype(np.float32) - cv2.inpaint(frame, m, 3, cv2.INPAINT_TELEA)

        want = detail(frames[ref], mask)[key]
        norm = float((want * want).sum())
        for i in sorted(places):
            dx, dy = places[i]
            move = np.float32([[1, 0, dx], [0, 1, dy]])
            m = cv2.warpAffine(mask, move, (W, H), flags=cv2.INTER_NEAREST)
            seen = cv2.warpAffine(key.astype(np.uint8), move, (W, H), flags=cv2.INTER_NEAREST) > 0
            if not m.any():
                continue
            blur, wanted = 0, detail(frames[ref], mask)
            if self.slides:
                beside = [abs(places[j][0] - dx) for j in (i - 1, i + 1) if j in places]
                blur = min(max(beside, default=0), 40)
                if blur > 2:        # a moving letter is smeared: erase and compare it as such
                    m = cv2.dilate(m, np.ones((1, blur | 1), np.uint8))
                    wanted = cv2.blur(wanted, (blur, 1))
            have = detail(frames[i], m)
            inside = cv2.warpAffine(key.astype(np.uint8), np.float32([[1, 0, -dx], [0, 1, -dy]]), (W, H),
                                    flags=cv2.INTER_NEAREST)  # letters of the reference that are on screen here
            kept = (cv2.warpAffine(inside, move, (W, H), flags=cv2.INTER_NEAREST) > 0)
            ys, xs = np.nonzero(kept & seen)
            if len(ys) < 8:
                continue
            refs = wanted[ys - dy, xs - dx]
            share = float((have[ys, xs] * refs).sum() / max((refs * refs).sum(), norm * 0.02))
            if self.slides:     # smeared letters match badly; a flash shows in the whole picture's contrast instead
                share = float(frames[i].std() / frames[ref].std())
            alpha = min(max(share, 0.0), 1.0)
            if alpha < (0.05 if self.slides else 0.2):
                continue
            clean = cv2.inpaint(new[i].copy(), m, 3, cv2.INPAINT_TELEA)
            if self.kind == "white" and self.slides:    # a name plate: its band is one flat colour
                band = np.zeros_like(m)
                band[STRIP[0]:STRIP[1]] = m[STRIP[0]:STRIP[1]]
                around = new[i, STRIP[0]:STRIP[1]][(m[STRIP[0]:STRIP[1]] == 0)]
                teal = around[(around[:, 1].astype(int) - around[:, 0] > 60) & (around[:, 1] > 180)]
                if len(teal) > 50:
                    clean[band > 0] = np.median(teal, axis=0)
            new[i] = over(clean, layer, alpha, (dx, dy), blur)
            changed[i] = True

    def track(self, frames, ref):
        """{frame: (dx, dy)}: where the reference's letters are, from the frame they come into view to the one they
        leave. Frames lost in a flash are filled in from their neighbours."""
        x0, y0, x1, y1 = self.rect
        tpl = core(frames[ref], self.rect, self.kind)[y0:y1, x0:x1].astype(np.float32)
        pad_x, pad_y = (x1 - x0) * 3 // 4, (y1 - y0) // 2 if self.kind == "dark" else 0

        def find(i):
            band = core(frames[i], (0, max(y0 - (40 if pad_y else 0), 0), W, min(y1 + (40 if pad_y else 0), H)),
                        self.kind).astype(np.float32)
            top = max(y0 - (40 if pad_y else 0), 0)
            band = cv2.copyMakeBorder(band[top:min(y1 + (40 if pad_y else 0), H)], pad_y, pad_y, pad_x, pad_x,
                                      cv2.BORDER_CONSTANT)
            found = cv2.matchTemplate(band, tpl, cv2.TM_CCOEFF_NORMED)
            _, score, _, (x, y) = cv2.minMaxLoc(np.nan_to_num(found, posinf=0, neginf=0))
            return (x - pad_x - x0, y - pad_y + top - y0), score

        places = {ref: (0, 0)}
        for step in (-1, 1):
            i, lost = ref, []
            while 0 <= i + step < len(frames) and len(lost) <= 3:
                i += step
                at, score = find(i)
                last = places[i - step * (len(lost) + 1)]
                if score < 0.4 or abs(at[0] - last[0]) > 90 or abs(at[1] - last[1]) > 30:
                    lost.append(i)
                    continue
                for n, j in enumerate(lost, 1):
                    f = n / (len(lost) + 1)
                    places[j] = tuple(round(a + (b - a) * f) for a, b in zip(last, at))
                places[i], lost = at, []
        return places


CAPTION, CAPTION_LAST, CAPTION_STEP = 19, 253, 22    # font size, middle of the last line, from line to line


def caption(english):
    """A caption of one line, or of two broken at the " / " of the table. Never narrowed: too wide is an error."""
    lines = [label(line, CAPTION, WHITE, BLACK, 2) for line in english.split(" / ")]
    if len(lines) > 2 or any(line.shape[1] > W - 16 for line in lines):
        raise ValueError(f"the caption does not fit in two lines: {english}")

    def draw(layer):
        for i, line in enumerate(reversed(lines)):
            lay(layer, line, W / 2, CAPTION_LAST - i * CAPTION_STEP)
    return draw


def spoken(english, x, y, size=13, limit=None):
    return lambda layer: lay(layer, label(english, size, INK, limit=limit), x, y)


STRIP = (236, 251)      # rows of a name plate's skyline band that are flat


def plate(english, x, y, size=56, limit=None):
    return lambda layer: lay(layer, label(english, size, WHITE, TEAL, 4, limit=limit), x, y)


def card(lines):
    def draw(layer):
        for english, x, y, size in lines:
            lay(layer, label(english, size, WHITE, BLUE, 2), x, y, "l")
    return draw


def texts(name):
    """[Text] of the movies with text that stands still or slides (0002, 0003)."""
    table = rows(name)
    out = []
    if name == "0002":
        where = {"Maya": (29.3, (70, 190, 190, 254), 128, 222), "Leia": (30.7, (264, 190, 434, 254), 350, 221),
                 "Piyo": (37.0, (82, 190, 204, 256), 142, 225), "Serena": (38.0, (246, 190, 412, 256), 330, 222),
                 "Murasaki": (45.0, (42, 190, 268, 256), 155, 224), "Ruru": (46.0, (244, 190, 416, 256), 332, 224)}
        for t0, t1, place, _, english in table:
            if place.startswith("name plate"):
                ref, rect, x, y = where[english]
                out.append(Text(float(t0), float(t1), ref, rect, "white",
                                plate(english, x, y, limit=rect[2] - rect[0] + 8), slides=True))
        english = [r[4] for r in table if r[2] == "song card"]
        out.append(Text(49.4, 53.6, 52.0, (124, 88, 212, 107), "card", card([(english[0], 127, 97, 11)])))
        out.append(Text(49.4, 53.6, 52.0, (140, 140, 242, 180), "card",
                        card([(english[2], 144, 146, 10), (english[3], 144, 159, 10), (english[4], 144, 173, 10)])))
    if name == "0003":
        captions = [r[4] for r in table if r[2] == "caption"]
        spoken_by = [r[4] for r in table if r[2] != "caption"]
        if (len(captions), len(spoken_by)) != (len(SHOWN), 3):
            raise ValueError("movies/0003.tsv does not have the lines the frame ranges are for")
        bubbles = [(1072, 1154, BEIGE), (1219, 1264, BEIGE), (1402, 1455, PINK)]
        for english, (frames, ref) in zip(captions, SHOWN):
            out.append(Caption(frames, ref, (40, 238, 442, 268), caption(english), bubbles,
                               glitch=range(1402, 1408)))
        for english, (first, last, colour), ref, rect, draw in zip(
                spoken_by, bubbles, (1109, 1244, 1415), ((156, 208, 340, 232), (204, 208, 290, 232), (130, 197, 334, 225)),
                (lambda e: spoken(e, 247, 219), lambda e: spoken(e, 246, 219), lambda e: spoken(e, 227, 210, 18, 170))):
            out.append(Bubble((first, last), ref, rect, draw(english), colour))
    return out


# the captions of 0003 in order: (first and last frame they show in, a frame where the Japanese shows whole)
SHOWN = [((99, 232), 150), ((253, 379), 307), ((409, 609), 502), ((649, 824), 727), ((835, 947), 884),
         ((956, 1094), 1019), ((1159, 1244), 1195), ((1270, 1407), 1319), ((1461, 1554), 1499)]


# ---- the staff roll

ROLL_W = 300            # the roll stays left of this
END = (40, 122, 440, 150)


SPEED = {"0004": 1.4655, "0005": 1.459}     # pixels a frame: where the frame-to-frame fit of each roll is best


def down(picture, frac):
    """The picture moved down by a fraction of a pixel."""
    return cv2.warpAffine(picture, np.float32([[1, 0, 0], [0, 1, frac]]), (picture.shape[1], picture.shape[0]),
                          borderMode=cv2.BORDER_REPLICATE)


def roll_strip(frames, offsets, dark_text):
    """The roll's letters as one tall mask: what stays the same at a height of the roll while the screen moves.
    Row y of the strip is at row y - offsets[i] of frame i."""
    height = H + int(offsets[-1]) + 1
    out = np.zeros((height, ROLL_W), np.uint8)
    grey = np.stack([down(cv2.cvtColor(f[:, :ROLL_W], cv2.COLOR_RGB2GRAY), o % 1) for f, o in zip(frames, offsets)])
    whole = offsets.astype(int)
    lit = np.array([f[:, :ROLL_W].max() > 120 for f in frames])     # not faded to black
    for y in range(height):
        at = np.flatnonzero((whole <= y) & (whole > y - H) & lit)[::2]
        if len(at) < 4:
            continue
        value = np.percentile(grey[at, y - whole[at]], 75 if dark_text else 25, axis=0)
        out[y] = value < 120 if dark_text else value > 140
    return out


def bands(strip):
    """[(y0, y1, x0)] of the lines of a roll."""
    used = np.flatnonzero((strip.sum(1) > 1))
    out = []
    for y in used:
        if out and y - out[-1][1] <= 1:
            out[-1][1] = y + 1
        else:
            out.append([y, y + 1])
    out = [(int(a), int(b)) for a, b in out if 5 < b - a <= 90]     # taller: the picture, where the roll fades
    out = [(a, b, int(np.flatnonzero(strip[a:b].any(0))[0])) for a, b in out]
    return [band for band in out if band[2] < 120]                  # every line starts at the left


def only_bands(strip):
    """The strip without what lies outside its lines."""
    out = np.zeros_like(strip)
    for a, b, _ in bands(strip):
        out[a:b] = strip[a:b]
    return out


TWO_BANDS = {"MAKING (crown)", "Sound Composer & Music Design"}     # a two-part logo, a head on two lines


def roll_lines(strip):
    """[(band, row of movies/0004.tsv)]: the lines of the roll on black, in order."""
    found = bands(strip)
    out, at = [], 0
    for row in rows("0004"):
        if row[0] == "end":
            continue
        take = 2 if row[2] in TWO_BANDS else 1
        if at + take > len(found):
            raise ValueError(f"the roll has {len(found)} bands, fewer than its lines; stopped at {row[1]}")
        out.append(((found[at][0], found[at + take - 1][1], found[at][2]), row))
        at += take
    if at != len(found):
        raise ValueError(f"{len(found) - at} bands of the roll have no line: {found[at:]}")
    return out


def place(lines, black, strip):
    """The lines of the roll on black found in the roll on the pictures, and that roll cut down to them: the two
    have the same letters at slightly different heights."""
    out, clean, shift = [], np.zeros_like(strip), 2
    for (y0, y1, x0), row in lines:
        if row[0] == "logo":        # a picture, which stays: only its place matters
            a, b = y0 - shift, y1 - shift
            out.append(((a, b, x0), row))
            clean[a:b] = strip[a:b]
            continue
        used = np.flatnonzero(black[y0:y1].any(0))
        x1 = int(used[-1]) + 1
        top = max(y0 - shift - 30, 0)
        window = strip[top:y1 - shift + 30, max(x0 - 4, 0):x1 + 4].astype(np.float32)
        found = cv2.matchTemplate(window, black[y0:y1, x0:x1].astype(np.float32), cv2.TM_CCOEFF_NORMED)
        _, score, _, (dx, dy) = cv2.minMaxLoc(np.nan_to_num(found, posinf=0, neginf=0))
        if score < 0.5:
            raise ValueError(f"the line {row[1]} is not where the other roll has it ({score:.2f})")
        a, x = top + dy, max(x0 - 4, 0) + dx
        shift = y0 - a
        out.append(((a, a + y1 - y0, x), row))
        near = cv2.dilate(black[y0:y1, x0:x1], np.ones((3, 3), np.uint8))
        clean[a:a + y1 - y0, x:x + x1 - x0] = strip[a:a + y1 - y0, x:x + x1 - x0] & near
    return out, clean


def roll_english(strip, lines, ink):
    """The English roll as an RGBA picture of the strip's height; logo rows stay empty, their pictures stay."""
    layer = np.zeros((strip.shape[0], W, 4), np.float32)
    actor = 0

    def put(text, x, y, limit):
        pic = label(text, 12, ink, font=ROLL_FONT if ink[0] > 128 else FONT, limit=limit)
        h, w = pic.shape[:2]
        y0, x0 = round(y - h / 2), int(x)
        dst = layer[y0:y0 + h, x0:x0 + w]
        a = pic[:dst.shape[0], :dst.shape[1], 3:] / 255
        dst[..., :3] = pic[:dst.shape[0], :dst.shape[1], :3] * a + dst[..., :3] * (1 - a)
        dst[..., 3:] = np.maximum(dst[..., 3:], 255 * a)

    for (y0, y1, x0), (kind, _, english) in lines:
        y = (y0 + y1) / 2
        if kind == "logo":
            continue
        if kind == "cast":
            actor = actor or 114
            part, voice = english.split("=")
            if part:
                put(part, x0, y, actor - x0 - 4)
            put(voice, actor, y, ROLL_W - actor)
        else:
            put(english, x0, y, ROLL_W - x0)
    return layer


def read_roll(name, frames):
    """(lines, strip) of the roll. 0004 has pictures behind its letters, so its lines are those of the roll on black
    (0005), found again."""
    black_frames = frames if name == "0005" else decode(original("0005"))
    black = only_bands(roll_strip(black_frames, np.arange(len(black_frames)) * SPEED["0005"], False))
    lines = roll_lines(black)
    if name == "0005":
        return lines, black
    return place(lines, black, roll_strip(frames, np.arange(len(frames)) * SPEED[name], True))


def staff_roll(name, frames, new, changed):
    """0004: black letters on the pictures' white side; 0005: white letters on black."""
    offsets = np.arange(len(frames)) * SPEED[name]
    dark = name == "0004"
    ink = (20, 20, 20) if dark else (245, 245, 245)
    lines, strip = read_roll(name, frames)
    logo_rows = np.zeros(strip.shape[0], bool)
    for (y0, y1, _), row in lines:
        if row[0] == "logo":
            logo_rows[y0 - 2:y1 + 2] = True
    erase = np.zeros_like(strip)        # a whole box for each line: the mask alone misses thin strokes
    for (y0, y1, _), row in lines:
        if row[0] != "logo":
            used = np.flatnonzero(strip[y0:y1].any(0))
            erase[max(y0 - 2, 0):y1 + 2, max(used[0] - 6, 0):used[-1] + 16] = 1      # a thin last ー is missed too
    # logos too: no part of the picture behind
    everything = erase | (cv2.dilate(strip, np.ones((5, 5), np.uint8)) > 0).astype(np.uint8)
    strip = strip * ~logo_rows[:, None]
    english = roll_english(strip, lines, ink)

    def window(tall, i):
        """The screen's rows of a mask of the strip in frame i, a pixel more where it lies between two."""
        y = int(offsets[i])
        return (tall[y:y + H] | tall[y + 1:y + H + 1]) > 0

    tall = np.pad(everything, ((0, H + 1), (0, 0)))
    erase = np.pad(erase, ((0, H + 1), (0, 0)))
    text_rows = np.pad(strip, ((0, H + 1), (0, 0)))
    english = np.pad(english, ((0, H + 2), (0, 0), (0, 0)))
    covers = np.stack([window(tall, i) if offsets[i] < strip.shape[0] else np.zeros((H, ROLL_W), bool)
                       for i in range(len(frames))])
    target = np.float32(ink)
    for i in range(len(frames)):
        if offsets[i] >= strip.shape[0] or (dark and i > len(frames) - 300 and frames[i, :100].max() < 30):
            break                       # the roll has left, or the copyright card
        y, frac = int(offsets[i]), offsets[i] % 1
        m = window(erase, i)
        here = english[y:y + H] * (1 - frac) + english[y + 1:y + H + 1] * frac
        if not m.any() and not here[..., 3].any():
            continue
        # the picture behind: the same pixel from the nearest frame where no letter covers it
        under = frames[i, :, :ROLL_W].copy()
        left = m.copy()
        for step in range(1, 60):
            for j in (i - step, i + step):
                if 0 <= j < len(frames) and left.any():
                    take = left & ~covers[j]
                    under[take] = frames[j, :, :ROLL_W][take]
                    left &= ~take
            if not left.any():
                break
        if left.any():
            under = cv2.inpaint(under, left.astype(np.uint8), 3, cv2.INPAINT_TELEA)
        under = np.where(m[..., None], under, frames[i, :, :ROLL_W])
        # how strongly the roll shows (it fades with the picture at both ends)
        solid = window(text_rows, i)
        alpha = 1.0
        if solid.sum() > 30:
            have = frames[i, :, :ROLL_W][solid].astype(np.float32) - under[solid]
            want = target - under[solid]
            alpha = float((have * want).sum() / max((want * want).sum(), 1))
            alpha = 1.0 if alpha > 0.8 else max(alpha, 0.0)
        clean = frames[i].copy()
        clean[:, :ROLL_W] = under
        new[i] = over(clean, here.astype(np.float32), alpha)
        changed[i] = True


def end_card(name, frames, new, changed):
    english = next(r[2] for r in rows("0004") if r[0] == "end")
    bright = [i for i in range(len(frames) - 300, len(frames))
              if frames[i, :100].max() < 30 and core(frames[i], END, "white").sum() > 200]
    ref = max(bright, key=lambda i: int(core(frames[i], END, "white").sum()))
    text = Text((bright[0]) / RATE, bright[-1] / RATE, ref / RATE, END, "white",
                lambda layer: lay(layer, label(english, 13, WHITE, limit=W - 20), W / 2, 136))
    # white on black: erase by painting black, the English as bright as the Japanese is
    letters = core(frames[ref], END, "white") > 0
    full = float(frames[ref][letters].mean())
    layer = np.zeros((H, W, 4), np.float32)
    text.draw(layer)
    for i in range(bright[0] - 45, len(frames)):
        level = float(frames[i][letters].mean()) / full
        if frames[i, :100].max() >= 30 or level < 0.03:
            continue
        clean = new[i].copy()
        clean[END[1]:END[3], END[0]:END[2]] = 0
        new[i] = over(clean, layer, min(level, 1.0))
        changed[i] = True


def render(name, pmf=None):
    """(original frames, English frames, which changed)."""
    frames = decode(pmf or original(name))
    with tempfile.TemporaryFile() as raw:
        new = np.asarray(np.memmap(raw, dtype=np.uint8, mode="w+", shape=frames.shape))
        new[:] = frames
    changed = np.zeros(len(frames), bool)
    if name in ("0002", "0003"):
        for text in texts(name):
            text.apply(frames, new, changed)
    else:
        staff_roll(name, frames, new, changed)
        end_card(name, frames, new, changed)
    return frames, new, changed


# ---- build

def key(name, *more):
    """A hash of what the English movie is made from: the movie, this file, the text and the fonts; and of `more`."""
    parts = [original(name), Path(__file__).read_bytes(), FONT.read_bytes(), ROLL_FONT.read_bytes()]
    parts += [(ROOT / "movies" / f"{n}.tsv").read_bytes() for n in ([name] if name < "0004" else ["0004"])]
    return hashlib.sha1(b"".join(hashlib.sha1(p).digest() for p in [*parts, *more])).hexdigest()


def build(name):
    """The English movie as bytes (cached under its key)."""
    pmf = original(name)
    path = CACHE / f"{name}-{key(name)[:16]}.pmf"
    if path.is_file():
        return path.read_bytes()
    _, new, changed = render(name, pmf)
    out = convert(pmf, new, changed)
    CACHE.mkdir(parents=True, exist_ok=True)
    for old in CACHE.glob(f"{name}-*.pmf"):
        old.unlink()
    path.write_bytes(out)
    return out


def patches():
    """{path on disc: bytes} of the four movies."""
    return {ON_DISC.format(name): build(name) for name in NAMES}


def on_iso(iso, name):
    """The movie as the image `iso` holds it."""
    import iso9660
    with open(iso, "rb") as f:
        lba, size = next((lba, size) for p, lba, size, _ in iso9660.listing(f) if p == ON_DISC.format(name))
        f.seek(lba * 2048)
        return f.read(size)


def runs(numbers):
    """"3, 7-9" for [3, 7, 8, 9]."""
    out = []
    for i in numbers:
        if out and i == out[-1][1] + 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def shows_original(old, new, seen):
    """Frames of `seen` (decoded) that are nearer the Japanese than the English render, where the two differ."""
    bad = []
    for i, (was, want, got) in enumerate(zip(old, new, seen)):
        differ = np.abs(want.astype(np.int16) - was).max(2) > 60
        if differ.sum() > 40:
            got = got[differ].astype(np.int16)
            if np.abs(got - want[differ]).mean() >= np.abs(got - was[differ]).mean():
                bad.append(i)
    return bad


def japanese_left(lines, old, seen):
    """Frames of `seen` in which a line's Japanese letters still stand: what stands out from their surroundings in the
    original frame stands out the same way. Measured on the frame itself, so a faded line counts too."""
    bad = set()
    for line in lines:
        for i, key, mask in line.japanese(old):
            if key.sum() < 60:
                continue
            was, got = (f.astype(np.float32) - cv2.inpaint(f, mask, 3, cv2.INPAINT_TELEA) for f in (old[i], seen[i]))
            was, got = was[key], got[key]
            power = float((was * was).sum())
            if power / was.size > 12 ** 2 and float((got * was).sum()) / power > 0.6:
                bad.add(i)
    return sorted(bad)


def problems(name, candidate=None):
    """What is wrong with `candidate` (the built movie when None): its layout against the original's, and its
    decoded pictures against the English render and the Japanese."""
    old, new = original(name), build(name) if candidate is None else candidate
    a, bad = packs(old), []
    if len(old) != len(new) or old[:HDR] != new[:HDR]:
        return ["size or header differ"]
    b = packs(new)
    if gops(a) != gops(b):
        bad.append("GOPs differ")
    if any(x[:14] != y[:14] or (any(s == 0xBD for s, *_ in i) and x != y) for (x, i), (y, _) in zip(a, b)):
        bad.append("a clock or an audio pack changed")
    seen = decode(new)
    if len(seen) != sum(n for *_, n in gops(a)):
        return bad + ["frames are missing"]
    frames, english, _ = render(name, old)
    if wrong := shows_original(frames, english, seen):
        bad.append(f"{len(wrong)} frames show the original where the English belongs: {runs(wrong)}")
    if name == "0003" and (wrong := japanese_left(texts(name), frames, seen)):
        bad.append(f"Japanese letters still show in frames {runs(wrong)}")
    return bad


def check(name, candidate=None, fresh=False):
    """(problems(), whether they were looked for now). A movie that passed is not decoded and drawn again while its
    bytes, what it is made from, this file and OpenCV are the same: work/movies/NAME-<hash>.passed says so."""
    candidate = build(name) if candidate is None else candidate
    passed = CACHE / f"{name}-{key(name, candidate, cv2.__version__.encode())}.passed"
    if passed.is_file() and not fresh:
        return [], False
    passed.unlink(missing_ok=True)
    if not (bad := problems(name, candidate)):
        CACHE.mkdir(parents=True, exist_ok=True)
        for old in CACHE.glob(f"{name}-*.passed"):
            old.unlink()
        passed.touch()
    return bad, True


def main(argv):
    cmd, args = argv[0], argv[1:]
    if cmd == "build":
        for name in args or NAMES:
            print(name, len(build(name)), "bytes")
        return 0
    if cmd == "check":
        fresh = "--fresh" in args
        iso = next((a for a in args if a != "--fresh"), None)
        bad, looked = [], 0
        for name in NAMES:
            found, now = check(name, on_iso(iso, name) if iso else None, fresh)
            bad += [f"{name}: {p}" for p in found]
            looked += now
        print("\n".join(bad + [f"movies: {len(NAMES)}, {len(bad)} problems ({looked} decoded now, "
                               f"{len(NAMES) - looked} passed before with the same bytes)"]))
        return bool(bad)
    if cmd == "sheet":
        name, out, times = args[0], args[1], [float(t) for t in args[2:]]
        frames, new, _ = render(name)
        picks = [min(round(t * RATE), len(frames) - 1) for t in times]
        cv2.imwrite(out, np.vstack([np.hstack([frames[i], np.zeros((H, 6, 3), np.uint8), new[i]]) for i in picks])[..., ::-1])
        return 0
    if cmd == "strip":
        frames = decode(original("0004"))
        lines, strip = read_roll("0004", frames)
        english = roll_english(strip, lines, (20, 20, 20))
        a = 255 - strip * 255
        b = over_white(english[:, :ROLL_W])
        both = np.hstack([a, np.full((len(a), 6), 128, np.uint8), b])
        n = (len(both) + 899) // 900
        both = np.vstack([both, np.full((n * 900 - len(both), both.shape[1]), 255, np.uint8)])
        cv2.imwrite(args[0], np.hstack([both[i * 900:(i + 1) * 900] for i in range(n)]))
        return 0
    sys.exit(__doc__)


def over_white(layer):
    a = layer[..., 3] / 255
    return (20 * a + 255 * (1 - a)).astype(np.uint8)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))

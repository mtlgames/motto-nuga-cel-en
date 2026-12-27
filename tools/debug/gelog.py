"""Which of our redrawn textures a frame really draws, and where on the screen: reads the GE display lists of a frame.
usage: python -X utf8 tools/debug/gelog.py SCENE.. [--iso ISO] [--states DIR]     textures and labels a scene's state draws

Library: `drawn(game, names)` plays two frames and returns {texture id: [(u0, v0, u1, v1, x0, y0, x1, y1)]}, one entry per
drawn piece in texels and screen pixels (the 64-pixel strips the game cuts pictures into are joined); no entries for a
texture drawn in 3D only, which has no place of its own on the screen.
`Names()` knows the textures of gfx/*.tsv by their pixels: an ART2 is drawn from where it was loaded or from a copy in
video memory, both as they are on the disc. In an English build an id with "JP:" in front is a texture that should have
been redrawn and was not."""
import argparse
import hashlib
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path += [str(HERE), str(HERE.parent)]
import art2
import gfx
import regen

ENQUEUE = (0x088CEA0C, 0x088CE9FC)          # import stubs of sceGeListEnQueue and sceGeListEnQueueHead
MEMORY = ((0x04000000, 0x04200000), (0x08000000, 0x0A000000))       # video memory, RAM
ROOT = HERE.parents[1]


def pixels(raw):
    """The pixel bytes of an ART2, without header and palette."""
    bpp, w, h, _ = art2.header(raw)
    return raw[32:32 + w * h * bpp // 8]


class Names:
    """Texture ids of gfx/*.tsv by the pixels the build puts in RAM for them (English) or the dump has (`jp`)."""

    def __init__(self, jp=False):
        self.rows = gfx.rows()                 # id -> [(place in gfx/, box, clear, text, style)]
        self.known = {}                        # length -> {md5 of the pixels: [ids]}: the same art can have two palettes
        built = {} if jp else gfx.redraws(self.rows)
        for key in self.rows:
            original = pixels(gfx.raw_of(key))
            self.add(key, original if jp else pixels(built[key][0]))
            if not jp and pixels(built[key][0]) != original:
                self.add("JP:" + key, original)

    def add(self, key, data):
        if len(set(data)) == 1:
            return                             # a cleared stroke: any empty memory would pass for it
        self.known.setdefault(len(data), {}).setdefault(hashlib.md5(data).digest(), []).append(key)

    def at(self, memory, address):
        for size, table in self.known.items():
            if ids := table.get(hashlib.md5(memory.get(address, size)).digest()):
                return ids
        return []


class Reader:
    """Memory of the stopped game, read in blocks of 64 KB."""

    def __init__(self, game):
        self.game, self.blocks = game, {}

    def get(self, address, size):
        address &= 0x0FFFFFFF
        out = []
        while size > 0:
            block = address & ~0xFFFF
            if block not in self.blocks:
                inside = any(low <= block < high for low, high in MEMORY)
                self.blocks[block] = self.game.read(block, 0x10000) if inside else bytes(0x10000)
            part = self.blocks[block][address - block:address - block + size]
            out.append(part)
            address, size = address + len(part), size - len(part)
        return b"".join(out)


def layout(vtype):
    """(size, offset and format of the texture coordinate, of the position) of a vertex; formats 1 s8, 2 s16, 3 float."""
    at, big = 0, 1
    places = {}
    for name, kind, count, sizes in (
            ("weight", vtype >> 9 & 3, (vtype >> 14 & 7) + 1, (0, 1, 2, 4)), ("tex", vtype & 3, 2, (0, 1, 2, 4)),
            ("colour", vtype >> 2 & 7, 1, (0, 0, 0, 0, 2, 2, 2, 4)), ("normal", vtype >> 5 & 3, 3, (0, 1, 2, 4)),
            ("pos", vtype >> 7 & 3, 3, (0, 1, 2, 4))):
        unit = sizes[kind]
        if not unit:
            continue
        at = (at + unit - 1) // unit * unit
        places[name] = at, kind
        at, big = at + unit * count, max(big, unit)
    return (at + big - 1) // big * big, places.get("tex"), places.get("pos")


def values(data, at, kind, count):
    return struct.unpack_from("<" + {1: "b", 2: "h", 3: "f"}[kind] * count, data, at)


def walk(memory, start):
    """Run a display list: yields (texture address, primitive, [(u, v, x, y)] or [] in 3D) of each textured draw."""
    pc, base, offset, stack = start & 0x0FFFFFFF, 0, 0, []
    vaddr = iaddr = vtype = texture = buffer = enabled = 0
    for _ in range(400000):
        word = struct.unpack("<I", memory.get(pc, 4))[0]
        op, data = word >> 24, word & 0xFFFFFF
        pc += 4
        target = ((base | data) + offset) & 0x0FFFFFFF
        if op == 0x01:
            vaddr = target
        elif op == 0x02:
            iaddr = target
        elif op == 0x08:
            pc = target & ~3
        elif op == 0x0A:
            stack.append((pc, offset))
            pc = target & ~3
        elif op == 0x0B and stack:
            pc, offset = stack.pop()
        elif op == 0x0C:
            return
        elif op == 0x10:
            base = (data & 0x0F0000) << 8
        elif op == 0x12:
            vtype = data
        elif op == 0x13:
            offset = data << 8
        elif op == 0x14:
            offset = pc - 4
        elif op == 0x1E:
            enabled = data & 1
        elif op == 0xA0:
            texture = data
        elif op == 0xA8:
            buffer = data
        elif op == 0x04:
            count, kind = data & 0xFFFF, data >> 16 & 7
            step, tex, pos = layout(vtype)
            index = vtype >> 11 & 3                 # bytes of an index, 0 without
            if enabled:
                points = []
                if vtype >> 23 & 1 and tex and pos and count < 5000 and index < 3:      # 2D: pixels, not a 3D position
                    order = struct.unpack(f"<{count}{'BH'[index - 1]}", memory.get(iaddr, count * index)) if index \
                        else range(count)
                    raw = memory.get(vaddr, step * (max(order, default=-1) + 1))
                    points = [values(raw, i * step + tex[0], tex[1], 2) + values(raw, i * step + pos[0], pos[1], 2)
                              for i in order]
                yield (texture | (buffer & 0x0F0000) << 8) & 0x0FFFFFFF, kind, points
            if index:
                iaddr += count * index
            else:
                vaddr += count * step


def boxes(points, kind):
    """The rectangles of a primitive as (u0, v0, u1, v1, x0, y0, x1, y1), u and v in the order of x and y."""
    per = {6: 2, 3: 6}.get(kind) or max(1, len(points))      # sprites, triangles two by two; a strip is one piece
    for i in range(0, len(points), per):
        part = points[i:i + per]
        left, right = min(part, key=lambda p: p[2]), max(part, key=lambda p: p[2])
        top, low = min(part, key=lambda p: p[3]), max(part, key=lambda p: p[3])
        yield left[0], top[1], right[0], low[1], left[2], top[3], right[2], low[3]


def joined(pieces):
    """Pieces side by side in the texture and on the screen as one, whatever order they were drawn in."""
    out = []
    for piece in sorted(set(pieces), key=lambda b: (b[1], b[5], b[4])):
        last = out[-1] if out else None
        if last and (last[1], last[3], last[5], last[7]) == (piece[1], piece[3], piece[5], piece[7]) \
                and abs(last[2] - piece[0]) <= 1 and abs(last[6] - piece[4]) <= 1:
            out[-1] = (*last[:2], *piece[2:4], *last[4:6], *piece[6:])
        else:
            out.append(piece)
    return out


def drawn(game, names):
    lists = []

    def hit(g):
        lists.append(g.regs()["a0"])

    for stub in ENQUEUE:
        game.breakpoint(stub, hit)
    game.play("2 -")
    for stub in ENQUEUE:
        game.run.ws.call("cpu.breakpoint.remove", address=stub)
        del game.breaks[stub]
    memory, found, known = Reader(game), {}, {}
    for start in dict.fromkeys(lists):
        for address, kind, points in walk(memory, start):
            if address not in known:
                known[address] = names.at(memory, address)
            for key in known[address]:
                found.setdefault(key, []).extend(boxes(points, kind))
    return {key: joined(pieces) for key, pieces in found.items()}


def labels(names, found):
    """[(texture, place in gfx/, text, screen box)] of the labels whose box was drawn whole, on the screen."""
    out = []
    for key, places in found.items():
        for where, (x, y, w, h), _, text, _ in names.rows.get(key, ()):
            for u0, v0, u1, v1, x0, y0, x1, y1 in places:
                if u0 == u1 or v0 == v1:
                    continue
                if min(u0, u1) <= x + 1 and max(u0, u1) >= x + w - 1 and min(v0, v1) <= y + 1 \
                        and max(v0, v1) >= y + h - 1:
                    fx, fy = (x1 - x0) / (u1 - u0), (y1 - y0) / (v1 - v0)
                    xs = sorted((x0 + (x - u0) * fx, x0 + (x + w - u0) * fx))
                    ys = sorted((y0 + (y - v0) * fy, y0 + (y + h - v0) * fy))
                    if xs[0] >= -4 and ys[0] >= -4 and xs[1] <= 484 and ys[1] <= 276:
                        out.append((key, where, text, tuple(round(v) for v in (xs[0], ys[0], xs[1] - xs[0],
                                                                              ys[1] - ys[0]))))
                        break
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenes", nargs="+")
    ap.add_argument("--iso", default=ROOT / "build" / "nugacel_en.iso")
    ap.add_argument("--states", default=ROOT / "work" / "states")
    ap.add_argument("--out", default=ROOT / "work" / "qa" / "gelog")
    ap.add_argument("--jp", action="store_true", help="the ISO is the dump")
    args = ap.parse_args()
    names, out = Names(args.jp), Path(args.out)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    state = lambda scene: str((Path(args.states) / f"{scene}.ppst").resolve())
    with regen.open_game(str(Path(args.iso).resolve()), out, state(args.scenes[0]), out / "memstick") as game:
        for i, scene in enumerate(args.scenes):
            if i:
                game.reload(state(scene))
            game.play("4 -")
            found = drawn(game, names)
            game.shot(f"{scene}.png")
            print(f"== {scene}: {len(found)} redrawn textures: "
                  + ", ".join(f"{k} x{len(v)}" for k, v in found.items()))
            for row in labels(names, found):
                print("  ", *row)


if __name__ == "__main__":
    main()

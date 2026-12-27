"""Show any strings in the game's own dialogue box, one shot each.
usage: python -X utf8 tools/debug/viewer.py ID.. [--tsv FILE] [--text S].. [--iso ISO] [--out DIR] [--host N]

ID is EVENT:LINE, line LINE (0 based) of dialogue in member EVENT of 05_Event.uni, read from --iso. --tsv takes
"id<TAB>text" lines (any source: tables, lore, EBOOT); --text takes literal strings. #n breaks a line.
The viewer warps to the host event, finds its script in RAM and overwrites its dialogue lines with the strings, in
order. A host line holds under 100 bytes, so a longer string is cut at #n (or by bytes) into several boxes.
tools/debug/torture.tsv holds every letter and sign of the English font: look at it after a font change.
Writes DIR/NNN.png and DIR/shown.tsv (shot, id, text); tools/skill.py sheet.py makes a contact sheet."""
import argparse
import shutil
import struct
import sys
from pathlib import Path

sys.path += [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import regen
import stcmdis
import warp
from text import encode

DIALOGUE = 0xCD
CURRENT_LINE = 0x09FFF250   # where the engine keeps its copy of the line being drawn
BOX_BYTES = 75              # longest piece put in one host line: many host lines hold that much
ROOT = Path(__file__).resolve().parents[2]


def event_script(iso, number):
    blob = regen.read_member(iso, "05_Event.uni", number)
    _, off, size = struct.unpack_from("<III", blob, 8)
    return blob[off:off + size]


def lines(script):
    """[(offset of the text bytes in the script, capacity, text bytes)] for every dialogue line."""
    found = []
    for o, call, op, params, data in stcmdis.walk(script):
        if call or op != DIALOGUE:
            continue
        start = o + 16 + 12 * len(params)
        for _, raw in stcmdis.blocks(data):
            found.append((start + 16, len(raw), raw.split(b"\0")[0]))
            start += 16 + len(raw)
    return found


def chunks(text, limit):
    """`text`, encoded as the build does it, in pieces of at most `limit` bytes, cut at #n where possible."""
    out, current = [], ""
    for i, part in enumerate(text.split("#n")):
        joined = part if not i or not current else current + "#n" + part
        if len(encode(joined)) <= limit:
            current = joined
            continue
        if current:
            out.append(current)
        current = part
        while len(encode(current)) > limit:
            cut = len(current)
            while len(encode(current[:cut])) > limit:
                cut -= 1
            out.append(current[:cut])
            current = current[cut:]
    return [encode(c) for c in out + [current] if c]


def collect(args):
    """[(id, text)] in the order given."""
    found = []
    for ident in args.ids:
        event, line = map(int, ident.split(":"))
        found.append((ident, lines(event_script(args.iso, event))[line][2].decode("cp932")))
    if args.tsv:
        for row in Path(args.tsv).read_text(encoding="utf-8").splitlines():
            if row:
                found.append(tuple(row.split("\t")[:2]))
    found += [(f"text{i}", t) for i, t in enumerate(args.text)]
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--tsv")
    ap.add_argument("--text", action="append", default=[])
    ap.add_argument("--iso", default=ROOT / "build" / "nugacel_en.iso")
    ap.add_argument("--out", default=ROOT / "work" / "qa" / "viewer")
    ap.add_argument("--host", type=int, default=57)
    args = ap.parse_intermixed_args()
    args.iso = str(Path(args.iso).resolve())
    wanted = collect(args)
    if not wanted:
        ap.error("no strings given")
    script = event_script(args.iso, args.host)
    host = lines(script)
    boxes = []   # (id, bytes, host slot)
    slot = 0
    for ident, text in wanted:
        for piece in chunks(text, BOX_BYTES):
            while slot < len(host) and host[slot][1] <= len(piece):
                slot += 1
            if slot == len(host):
                raise SystemExit(f"host event {args.host} is full after {len(boxes)} boxes: give fewer strings")
            boxes.append((ident, piece, slot))
            slot += 1

    out = Path(args.out)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    by_slot = {s: (ident, piece) for ident, piece, s in boxes}
    with warp.Warp(args.iso, out) as g:
        g.warp(warp.EVENT, args.host)
        anchor_at, _, anchor = max(host, key=lambda h: len(h[2]))

        def patch():
            """Overwrite the host lines in every copy of the script in RAM; how many copies there were."""
            ram = regen.heap(g)
            copies, at = 0, ram.find(anchor)
            while at >= 0:
                base = at - anchor_at
                if all(ram[base + o:base + o + len(t)] == t for o, _, t in host):
                    for s, (_, piece) in by_slot.items():
                        offset, size, _ = host[s]
                        g.write(regen.HEAP[0] + base + offset, piece.ljust(size, b"\0"))
                    copies += 1
                at = ram.find(anchor, at + 1)
            return copies

        patched = 0
        for _ in range(12):   # the script is loaded, then copied, before the first line is drawn
            g.play("10 -")
            patched += patch()
        if not patched:
            raise SystemExit("the host script never appeared in RAM")
        # presses don't map to lines (fades swallow some), so read which line the engine is showing after each one
        waiting = {piece: ident for ident, piece, _ in boxes}
        shown = []
        for _ in range(3 * slot + 20):
            g.play("120 -")
            current = g.read(CURRENT_LINE, 128).split(b"\0")[0]
            if current in waiting:
                g.play("240 -")   # let the text finish typing out
                name = f"{len(shown):03d}.png"
                g.shot(name)
                shown.append(f"{name}\t{waiting.pop(current)}\t{current.decode('cp932')}\n")
            if not waiting:
                break
            g.play("6 circle")
    (out / "shown.tsv").write_text("".join(shown), encoding="utf-8")
    print(f"{len(shown)} boxes in {out}")
    if waiting:
        raise SystemExit(f"never shown: {sorted(waiting.values())}")


if __name__ == "__main__":
    main()

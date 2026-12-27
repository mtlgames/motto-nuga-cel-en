"""Log every string the game lays out on a route: which code asked for it and which window it lands in.
usage: python -X utf8 tools/debug/textlog.py OUT [--scene NAME | --warp CAT NUM] [--route ROUTE] [--iso ISO]
           [--work DIR] [--saves DIR] [--keep-state FILE] [--every N] [--slots]      (cold boot without the first two)

Breaks at the engine's TextSet (docs/re/engine.md). OUT/text.tsv: frame, caller, window name, text; one row per
different (caller, window, text). OUT/end.png is the last frame, and OUT/NNN.png every --every steps of the route.
--scene starts from DIR/states/NAME.ppst; ROUTE is played from there ($X macros are not expanded).
regen.py --log does the same for every scene of scenes.tsv."""
import argparse
import shutil
import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import regen
import warp

TEXT_SET = 0x088A1B64    # in TextSet(window name, string), once engine.py's tokens are expanded: s0 is the string
SLOTS = 0x09E92E04       # 64 windows of 0x120 bytes: u16 1 while alive, name at +2, first object at +0x22
OBJECTS = 0x09E84E04     # 28 bytes each: type, code, next, -, colour, x, y, width, scale, x scale, time
SLOT_SIZE = 0x120
ROOT = Path(__file__).resolve().parents[2]


class Log:
    def __init__(self, game):
        self.rows, self.seen = [], set()
        game.breakpoint(TEXT_SET, self.hit)

    def hit(self, game):
        r = game.regs()
        raw = game.read(r["s0"], 2048).split(b"\0")[0]
        window = "(none)"      # v0: number of the window called for, or -1
        if r["v0"] < 64:
            window = game.read(SLOTS + r["v0"] * SLOT_SIZE + 2, 32).split(b"\0")[0].decode("ascii", "replace")
        caller = game.u32(r["sp"] + 0x1C)
        key = (caller, window, raw)
        if raw and key not in self.seen:
            self.seen.add(key)
            self.rows.append((game.f, caller, window, raw))

    def text(self):
        return "".join(f"{f}\t{ra - 8:08x}\t{window}\t{raw.decode('cp932', 'replace')!r}\n"
                       for f, ra, window, raw in self.rows)


def slots(game):
    """[(window number, its record, [objects])] of the live windows; an object is (type, code, x, y, width, scales)."""
    objects = game.read(OBJECTS, 0x800 * 28)
    table = game.read(SLOTS, 64 * SLOT_SIZE)
    found = []
    for n in range(64):
        head = table[n * SLOT_SIZE:(n + 1) * SLOT_SIZE]
        nxt = struct.unpack_from("<H", head, 0x22)[0]
        chain = []
        while nxt < 0x800 and len(chain) < 0x800:
            kind, code, after, _, _, x, y, w, scale, xscale, _ = struct.unpack_from("<5H3h3f", objects, nxt * 28)
            chain.append((kind, code, x, y, w, round(scale, 3), round(xscale, 3)))
            nxt = after
        if chain:
            found.append((n, head, chain))
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--scene")
    ap.add_argument("--warp", nargs=2, type=int)
    ap.add_argument("--route", default="60 -")
    ap.add_argument("--iso", default=ROOT / "build" / "nugacel_en.iso")
    ap.add_argument("--work", default=ROOT / "work")
    ap.add_argument("--saves", help="memory stick folder to start with (copied), e.g. of a scene that saved")
    ap.add_argument("--keep-state", help="write a savestate of the last frame here")
    ap.add_argument("--poke", action="append", default=[], metavar="ADDR=VALUE|*PTR+OFFSET=VALUE",
                    help="write a 32-bit value (all hex) before the route; *PTR+OFFSET follows a pointer first")
    ap.add_argument("--every", type=int, default=0)
    ap.add_argument("--slots", action="store_true", help="also print the text windows alive at the end")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    state = Path(args.work) / "states" / f"{args.scene}.ppst" if args.scene else None
    memstick = out / "memstick"
    shutil.rmtree(memstick, ignore_errors=True)
    if args.saves:
        shutil.copytree(args.saves, memstick)
    for old in out.glob("*.png"):
        old.unlink()
    with regen.open_game(str(Path(args.iso).resolve()), out, state, memstick) as g:
        if args.warp:
            g.warp(*args.warp)   # clears the breakpoints, so the log starts after it
        for poke in args.poke:
            where, value = poke.split("=")
            base, _, offset = where.lstrip("*").partition("+")
            address = int(base, 16)
            if where.startswith("*"):
                address = g.u32(address)
            g.poke32(address + int(offset or "0", 16), int(value, 16))
        log = Log(g)
        for i, step in enumerate(regen.expand(args.route, {}).split(";")):
            g.play(step)
            if args.every and i % args.every == 0:
                g.shot(f"{i:03d}.png")
        g.shot("end.png")
        if args.keep_state:
            g.run.ws.call("cpu.breakpoint.remove", address=TEXT_SET)
            g.run.save_state(str(Path(args.keep_state).resolve()))
        (out / "text.tsv").write_text(log.text(), encoding="utf-8")
        print(f"{len(log.rows)} strings in {out / 'text.tsv'}")
        if args.slots:
            for n, head, chain in slots(g):
                name = head[2:0x22].split(b"\0")[0].decode("ascii", "replace")
                x, y = struct.unpack_from("<2f", head, 0x34)
                scale = struct.unpack_from("<f", head, 0xCC)[0]
                right = max(c[2] + c[4] for c in chain)
                print(f"{n} {name} at {x:.0f},{y:.0f} scale {scale:.2f}: {len(chain)} objects, x {chain[0][2]}..{right}, "
                      f"y {min(c[3] for c in chain)}..{max(c[3] for c in chain)}, scales {sorted({c[5:] for c in chain})}")


if __name__ == "__main__":
    main()

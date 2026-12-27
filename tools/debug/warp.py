"""Warp from a cold boot to any event script or flow script, and shoot what it shows.
usage: python -X utf8 tools/debug/warp.py CAT NUM [--iso ISO] [--out DIR] [--pages N] [--every N]

The game loads every scene with one EBOOT routine, load(category, number): category 5 is a member of 05_Event.uni,
category 1 a member of 01_Minku_gz.uni. A new game asks for (5, 1), the prologue; the warp rewrites that request.
--pages presses circle N times (one press every --every frames) and shoots after each."""
import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import gamemem

LOAD = 0x08824E08         # load(category a0, number a1, ...)
LOADER = 0x08824C34       # what LOAD calls, and other callers too: archive in a1, member in a2
EVENT, FLOW = 5, 1
# boot, skip the opening movie, New Game, difficulty, options, random name, finish, confirm
NEW_GAME = ("1500 -;6 start;300 -;8 left;60 -;8 circle;180 -;8 circle;180 -;8 circle;180 -;"
            "8 select;60 -;8 start;90 -;8 up;30 -;8 circle")
WARP_LIMIT = 40           # at most this many 30-frame steps between the confirm and the load request


class Warp(gamemem.Game):
    def warp(self, cat, num):
        """Play a new game up to the first event request and replace it. Raises when the game never asks."""
        self.hit = False

        def swap(game):
            r = game.regs()
            if not game.hit and (r["a0"], r["a1"]) == (EVENT, 1):
                game.set_reg("a0", cat)
                game.set_reg("a1", num)
                game.hit = True

        self.play(NEW_GAME)
        self.breakpoint(LOAD, swap)
        for _ in range(WARP_LIMIT):
            self.play("30 -")
            if self.hit:
                break
        if not self.hit:
            raise RuntimeError("the new game never asked for event (5, 1)")
        self.run.ws.call("cpu.breakpoint.remove", address=LOAD)
        self.breaks.clear()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cat", type=int)
    ap.add_argument("num", type=int)
    ap.add_argument("--iso", default="build/nugacel_en.iso")
    ap.add_argument("--out", default="work/qa/warp")
    ap.add_argument("--pages", type=int, default=6)
    ap.add_argument("--every", type=int, default=150)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("p*.png"):
        old.unlink()
    with Warp(args.iso, out) as g:
        g.warp(args.cat, args.num)
        for page in range(args.pages):
            g.play(f"{args.every - 6} -")
            g.shot(f"p{page:03d}.png")
            g.play("6 circle")
        print("flow", g.flow())


if __name__ == "__main__":
    main()

"""Show every string of a table in the game's own window, a few at a time: the string viewer for menus.
usage: python -X utf8 tools/debug/swap.py [HOST..] [--iso ISO] [--out DIR] [--states DIR] [--jobs N] [--limit N] [--probe]

swap_hosts.tsv: host, scene, route, window, groups, crop. A host is a scene (its savestate) and the presses that make the
game draw `window`; wherever the game then hands the engine a string of one of `groups` (tools/fit.py) for that window,
the hook at TextSet gives it the next string of the group nobody has seen yet (`A>B`: where strings of A stand, strings of B are shown). So the frame, the tags, the scale and
the place are the game's, and only the words are chosen here. The state is loaded again until the group is through.
Out (work/qa/swap): HOST/NNN.png, HOST/shown.tsv (shot, id, text as drawn), HOST/log.txt (TEXT <key of id and English>,
for textcover.py; see tools/cover.py). --probe draws a host once, unchanged, and prints what its windows were given."""
import argparse
import re
import shutil
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path += [str(HERE), str(HERE.parent)]
import cover
import regen
import textlog

ROOT = HERE.parents[1]
TAG = rb"#(?:n|[A-Z][A-Za-z]*\[[^\]]*\])"
BUFFER_BYTES = 4000          # the engine's expansion buffer has 4,096
EXPAND_AT = 0x088A1B5C       # TextSet's call of the stub that expands tokens (engine.py)


class Swapper:
    """Hands out the strings of `groups`, one per place of the window, the same one again until next() is called."""

    def __init__(self, groups, language="en"):
        here, _, give = groups.partition(">")
        groups, give = here.split(","), (give or here).split(",")
        entries = [e for e in cover.entries() if cover.fit.group(e) in give]
        known = {cover.pattern(e[language]) for e in cover.entries()
                 if cover.fit.group(e) in groups and len(e[language]) > 1}
        whole = b"|".join(sorted(known, key=len, reverse=True))      # the longest first; found between tags only
        edge = rb"(?=#|$|\x81\x40|\s)" if "hero_name" in groups else rb"(?=#|$|\x81\x40)"
        front = rb"(^|\]|#n|\x81\x40|\s)" if "hero_name" in groups else rb"(^|\]|#n|\x81\x40)"
        self.find = re.compile(front + rb"(" + whole + rb")" + edge, re.S)
        self.language, self.queue, self.places, self.shown = language, entries, {}, []

    def next(self):
        self.places, now = {}, list(self.places.values())
        return now

    def replace(self, window, raw):
        count = 0

        def one(m):
            nonlocal count
            place = (window, count)
            count += 1
            if place not in self.places:
                if not self.queue:
                    return m[0]
                self.places[place] = self.queue.pop(0)
            return m[1] + cover.sample(self.places[place][self.language])
        return self.find.sub(one, raw), count


def buffer_address(game):
    """The expansion buffer: engine.py's stub loads it with lui/addiu into t3."""
    jump = game.u32(EXPAND_AT)
    stub = 0x08000000 | (jump & 0x3FFFFFF) << 2
    high = None
    for at in range(stub, stub + 0x200, 4):
        word = game.u32(at)
        if word >> 16 == 0x3C0B:                       # lui t3, high
            high = (word & 0xFFFF) << 16
        elif word >> 16 == 0x256B and high is not None:   # addiu t3, t3, low
            low = word & 0xFFFF
            return high + low - (0x10000 if low & 0x8000 else 0)
    raise RuntimeError("no expansion buffer in the stub")


def play_host(host, args):
    name, scene, route, window, groups, _ = host
    out = Path(args.out) / name
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    state = str((Path(args.states) / f"{scene}.ppst").resolve())
    swapper = Swapper(groups)
    total, rows, seen, calls = len(swapper.queue), [], [], []
    with regen.open_game(str(Path(args.iso).resolve()), out, state, out / "memstick") as game:
        buffer = buffer_address(game)

        def hit(g):
            r = g.regs()
            raw = g.read(r["s0"], min(BUFFER_BYTES, regen.HEAP[1] - r["s0"])).split(b"\0")[0]
            shown_in = "(none)"
            if r["v0"] < 64:
                record = g.read(textlog.SLOTS + r["v0"] * textlog.SLOT_SIZE + 2, 32)
                shown_in = record.split(b"\0")[0].decode("ascii", "replace")
            calls.append((shown_in, raw))
            if args.probe or not re.fullmatch(window, shown_in):
                return
            new, count = swapper.replace(shown_in, raw)
            if count:
                new = re.sub(rb"#Speed\[[^\]]*\]", b"#Speed[0]", new)
                if len(new) >= BUFFER_BYTES:
                    raise RuntimeError(f"{name}: {len(new)} bytes do not fit the engine's buffer")
                g.write(buffer, new + b"\0")
                g.set_reg("s0", buffer)

        game.breakpoint(textlog.TEXT_SET, hit)
        steps = regen.expand(route, {})
        number = idle = 0
        while swapper.queue and number < args.limit:
            if number:
                game.reload(state)
            for step in steps.split(";"):
                game.step(step)
            shot = f"{number:03d}.png"
            game.shot(shot)
            number += 1
            now = swapper.next()
            for e in now:
                rows.append(f"{shot}\t{e['id']}\t{e['en']}\n")
                seen.append(cover.key(e))
            idle = 0 if now else idle + 1
            if args.probe or idle > 1:
                break
    (out / "shown.tsv").write_text("".join(rows), encoding="utf-8")
    (out / "log.txt").write_text("".join(f"TEXT {k:08x}\n" for k in seen), encoding="utf-8")
    if args.probe:
        for shown_in, raw in dict.fromkeys(calls):
            print(name, shown_in, raw.decode("cp932", "replace")[:400])
    return total, len(seen), number


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hosts", nargs="*")
    ap.add_argument("--iso", default=ROOT / "build" / "nugacel_en.iso")
    ap.add_argument("--out", default=ROOT / "work" / "qa" / "swap")
    ap.add_argument("--states", default=ROOT / "work" / "states")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--limit", type=int, default=1000, help="shots per host at most")
    ap.add_argument("--probe", action="store_true")
    args = ap.parse_args()
    table = [line.split("\t") for line in (HERE / "swap_hosts.tsv").read_text(encoding="utf-8").splitlines()
             if line and line[0] != "#"]
    wanted = [row for row in table if not args.hosts or row[0] in args.hosts]
    if unknown := set(args.hosts) - {row[0] for row in table}:
        ap.error(f"no host {sorted(unknown)}")
    failed = 0

    def run(host):
        try:
            return host[0], play_host(host, args), ""
        except Exception as exc:
            (Path(args.out) / host[0] / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
            return host[0], None, repr(exc)

    with ThreadPoolExecutor(args.jobs) as pool:
        for name, result, error in pool.map(run, wanted):
            if error:
                failed += 1
                print(f"{name}: {error}", flush=True)
            else:
                total, seen, shots = result
                failed += seen < total and not args.probe
                print(f"{name}: {seen} of {total} strings in {shots} shots", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

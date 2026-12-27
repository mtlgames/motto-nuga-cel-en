"""Tour of the event scripts: play every event line by line, each choice both ways, one shot per line.
usage: python -X utf8 tools/tour.py [EVENT..] [--iso ISO] [--out DIR] [--jobs N] [--fresh]

Out (work/qa/tour): ev/NNN/LINE.png (LINE = the instruction's index, as in script/event ids), ev/NNN/lines.tsv
(line, kind, what the engine was given), ev/NNN/loads.tsv (first shot after it, archive number and member of each file
the game loaded: 3 is 03_cg, 8 is 08_cg_stand) and ev/NNN/done with the hash of the event's script, the pictures it loads and
the engine. An event whose hash is unchanged is not played again. Lines never shown are listed at the end; exit 1 if an event failed.

Each worker keeps one emulator and starts every event from a state it made itself from a cold boot on this ISO, just
before the new game's last confirm (debug/warp.py), so a line of an event costs its typing time only."""
import argparse
import hashlib
import multiprocessing as mp
import re
import shutil
import struct
import sys
import time
import traceback
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path += [str(HERE), str(HERE / "debug"), str(HERE / "recon")]
import regen
import stcmdis
import textlog
import viewer
import warp

ROOT = HERE.parent
SPOKEN, CHOICE, LESSON = 0xCD, 0xD3, 0xF9
KINDS = {SPOKEN: "line", CHOICE: "choice", LESSON: "lesson"}
COMMENT = 0x0C              # an instruction the interpreter steps over (docs/re/engine.md, Scripts)
# What straighten() keeps: lines, names, portraits, pictures, fades, the event screen itself, choices and their wait
STAGE = {SPOKEN, CHOICE, LESSON, 0xFE, 0xD4, 0xD1, 0xCE, 0xD0, 0xA2, 0xA0, 0xB5, 0x9E, 0xCB, 0xCC, 0xC8, 0xC9, COMMENT}
TAGS = re.compile(rb"#(?:Kn|Scale|Speed|Pos|Color|Style|X|Y|LineH|Width|Effect)\[[^\]]*\]")
# frames without a new string before an event counts as over: before its first line (event 1 opens with a movie of 52 s),
# between lines, after its last line
IDLE_AT_START, IDLE, IDLE_AT_END = 4200, 1200, 240
STALE = 12                  # known lines in a row: a lesson that waits for a move this tour does not make (event 2)
ART = {1: "01_Minku_gz.uni", 3: "03_cg_gz.uni", 6: "06_Taka_gz.uni", 7: "07_Fuzzy_gz.uni", 8: "08_cg_stand_gz.uni"}
VERSION = b"4"                # change it when walk() changes what a shot shows, or start() what is logged: all are played again
FLOW_FIRST = 500            # members of 01_Minku from here on are flow scripts; the lower ones are resources


def plain(raw):
    """A string without the tags the engine or the script puts around it."""
    return TAGS.sub(b"", raw)


def script_lines(iso, event):
    """{instruction index: (kind, bytes)} of everything the event shows."""
    out = {}
    for i, (_, call, op, _, data) in enumerate(stcmdis.walk(viewer.event_script(iso, event))):
        if not call and op in KINDS:
            raws = [raw for _, raw in stcmdis.blocks(data)]
            text = max((r.split(b"\0")[0] for r in raws), key=len, default=b"")
            if text:
                out[i] = KINDS[op], text
    return out


class Tour(warp.Warp):
    """One emulator that plays event after event."""

    def prepare(self, state):
        """Cold boot up to the last confirm of a new game."""
        steps = warp.NEW_GAME.split(";")
        self.play(";".join(steps[:-1]))
        self.run.save_state(str(state))
        self.state = str(state)

    def load(self, state):
        self.run.press(())
        self.run.ws.call("game.state.load", path=str(state), wait=True)
        self.run.base = self.run.ws.call("cpu.status")["us"]
        self.f = 0

    def start(self, event):
        for address in list(self.breaks):
            self.run.ws.call("cpu.breakpoint.remove", address=address)
        self.breaks.clear()
        self.load(self.state)
        self.swapped, self.next_flow, self.loads = False, None, []

        def request(game):
            r = game.regs()
            cat, num = r["a0"], r["a1"]
            if not game.swapped:
                if (cat, num) == (warp.EVENT, 1):
                    game.set_reg("a1", event)
                    game.swapped = True
            elif cat == warp.EVENT or cat == warp.FLOW and num >= FLOW_FIRST:
                game.next_flow = cat, num

        def loaded(game):       # LOAD ends here too, but the lessons ask for their pictures here directly
            r = game.regs()
            if r["a1"]:         # (0, 0) is asked for every frame while nothing loads
                game.loads.append((r["a1"], r["a2"]))

        self.breakpoint(warp.LOAD, request)
        self.breakpoint(warp.LOADER, loaded)
        self.log = textlog.Log(self)
        self.play(warp.NEW_GAME.split(";")[-1])
        for _ in range(warp.WARP_LIMIT):
            self.play("30 -")
            if self.swapped:
                return
        raise RuntimeError("the new game never asked for event (5, 1)")

    def typing(self):
        """Frames until every letter of every event window is typed out (a letter's clock runs up from below zero)."""
        objects = self.read(textlog.OBJECTS, 0x800 * 28)
        table = self.read(textlog.SLOTS, 64 * textlog.SLOT_SIZE)
        left = 0.0
        for n in range(64):
            head = table[n * textlog.SLOT_SIZE:(n + 1) * textlog.SLOT_SIZE]
            if not head[2:].startswith(b"Event"):
                continue
            at, count = struct.unpack_from("<H", head, 0x22)[0], 0
            while at < 0x800 and count < 0x800:
                left = max(left, -struct.unpack_from("<f", objects, at * 28 + 24)[0])
                at, count = struct.unpack_from("<H", objects, at * 28 + 4)[0], count + 1
        return left


def straighten(game, iso, event):
    """Make the loaded script run every instruction from `main` to its end, once each: in every copy in RAM, whatever
    is not in STAGE becomes a comment, which the interpreter steps over. Returns how many copies there were."""
    script = viewer.event_script(iso, event)
    names = {name: at for at, name in stcmdis.exports(script).items()}
    steps = [(o, call, op) for o, call, op, *_ in stcmdis.walk(script) if o >= names["main"]]
    edits = [o + 4 for o, call, op in steps[:-1] if not call and op not in STAGE]
    texts = []                  # (offset of its bytes in the script, text) of everything the event shows
    for o, call, op, params, data in stcmdis.walk(script):
        if not call and op in KINDS:
            at = o + 16 + 12 * len(params)
            for _, raw in stcmdis.blocks(data):
                texts.append((at + 16, raw.split(b"\0")[0]))
                at += 16 + len(raw)
    anchor_at, anchor = max(texts, key=lambda t: len(t[1]))
    ram, copies = regen.heap(game), 0
    at = ram.find(anchor)
    while at >= 0:
        # a line can stand twice in a script: only where all the others are in their places is this the start
        if all(ram.startswith(text, at - anchor_at + o) for o, text in texts):
            for o in edits:
                game.poke32(regen.HEAP[0] + at - anchor_at + o, COMMENT)
            copies += 1
        at = ram.find(anchor, at + 1)
    return copies


def walk(game, event, lines, out, shown, rows, branches=True):
    """Play from where the game stands to the event's end, or to a line already shown after a choice. Without
    `branches` the script is a straight one: the first answer of a choice will do."""
    pending, last, idle, stale = [], -1, 0, 0       # pending: (state, instruction index of the choice, option)
    here = set()                                    # lines of this walk (`shown` also has those of the walk before)
    by_text = {}
    for i, (_, text) in lines.items():
        by_text.setdefault(plain(text), []).append(i)
    answers, run = [], []                 # the options of each choice: instructions one after the other
    for i, (kind, text) in lines.items():
        if kind == "choice":
            if run and i != run[-1] + 1:
                answers.append(run)
                run = []
            run.append(i)
    answers += [run] if run else []
    branch = False

    def match(raw):
        """Instructions whose string this is: one, or all the options of a choice, which come as one list."""
        ids = by_text.get(plain(raw))
        if ids:
            return [next((i for i in ids if i > last), ids[0])]
        found = [run for run in answers if all(plain(lines[i][1]) in raw for i in run)]
        return next((run for run in found if run[0] > last), found[0] if found else [])

    while True:
        game.play("10 -")
        new, drawn = [], list(game.log.rows)   # a line can be drawn while circle is still held: clear after reading
        game.log.rows.clear()
        game.log.seen.clear()
        for _, _, window, raw in drawn:
            new += [(i, window, raw) for i in match(raw)]
        limit = IDLE_AT_START if last < 0 else IDLE_AT_END if last == max(lines) else IDLE
        over = game.next_flow is not None or idle > limit
        if new:
            idle = 0
            choices = [i for i, _, _ in new if lines[i][0] == "choice"]
            game.play("6 -")
            if not choices and game.typing() > 30:
                game.play("4 circle")   # a press while a line types out completes it (a choice would be answered)
            game.play("14 -")           # the balloon fades in
            for _ in range(60):
                if not game.typing():
                    break
                game.play("10 -")
            game.play("8 -")            # the last letter shows a moment after its clock has run out
            if not choices and any(match(raw) for *_, raw in game.log.rows):
                continue                # the press came a frame late and turned the page: the line counts as missed
            fresh = [i for i, _, _ in new if i not in shown]
            stale = 0 if {i for i, *_ in new} - here else stale + 1
            here.update(i for i, *_ in new)
            for i, window, raw in new:
                if i not in shown:
                    rows.append(f"{i}\t{lines[i][0]}\t{window}\t{raw.decode('cp932', 'replace')}\n")
                shown.add(i)
            last = max(i for i, _, _ in new)
            if fresh:
                game.shot(f"{min(fresh):04d}.png")
                with open(out / "loads.tsv", "a", encoding="utf-8") as f:
                    f.writelines(f"{min(fresh):04d}\t{cat}\t{num}\n" for cat, num in game.loads)
                game.loads.clear()
            if choices and fresh and branches:
                state = out / f"choice{min(choices):04d}.ppst"
                game.run.save_state(str(state.resolve()))
                pending += [(state, last, k) for k in range(1, len(choices))]
            elif branches and not fresh and (branch or choices):
                over = True           # the branch has joined lines already seen, or the script asks again
            over = over or stale > STALE
            if not over:
                game.play("6 circle")
        else:
            idle += 10
            if idle % 60 == 0 and not over:
                game.play("6 circle")
        if over:
            if not pending:
                return
            state, last, option = pending.pop()
            game.load(state.resolve())
            game.next_flow, idle, branch = None, 0, True
            game.play("10 -;" + "6 down;14 -;" * option)
            game.log.rows.clear()     # moving the cursor draws the list again: that is not the script asking again
            game.log.seen.clear()
            game.play("6 circle")


def key(iso, event):
    h = hashlib.sha1(viewer.event_script(iso, event))
    h.update((HERE / "engine.py").read_bytes() + (ROOT / "fonts" / "latin.png").read_bytes() + VERSION)
    return h.hexdigest()


@lru_cache(None)
def art_hash(iso, archive, member):
    return hashlib.sha1(regen.read_member(iso, ART[archive], member)).digest()


def stamp(iso, event, folder):
    """What the shots of an event depend on: its script and the engine, and the pictures it loaded."""
    h, loads = hashlib.sha1(key(iso, event).encode()), folder / "loads.tsv"
    if loads.is_file():
        rows = (row.split("\t")[1:] for row in loads.read_text(encoding="utf-8").splitlines())
        for archive, member in sorted({(int(a), int(m)) for a, m in rows}):
            if archive in ART:
                h.update(art_hash(iso, archive, member))
    return h.hexdigest()


def play_straight(game, iso, event, lines, folder, shown, rows):
    game.start(event)
    copies = 0
    for _ in range(12):         # the script is loaded, then copied, before its first line
        copies += straighten(game, iso, event)
        game.play("10 -")
    if not copies:
        raise RuntimeError("the script never appeared in RAM")
    walk(game, event, lines, folder, shown, rows, branches=False)


def play_event(game, iso, event, folder):
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    game.run.out = str(folder)
    lines, shown, rows = script_lines(iso, event), set(), []
    game.start(event)
    walk(game, event, lines, folder, shown, rows)
    if set(lines) - shown:      # behind a condition the new game does not meet, or after a battle
        rows.append("-\tstraight\t\t\n")
        play_straight(game, iso, event, lines, folder, shown, rows)
    for state in folder.glob("*.ppst"):
        state.unlink()
    (folder / "lines.tsv").write_text("".join(rows), encoding="utf-8")
    missed = "".join(f"{i}\t{k}\t{t.decode('cp932', 'replace')}\n" for i, (k, t) in lines.items() if i not in shown)
    (folder / "missed.tsv").write_text(missed, encoding="utf-8")
    (folder / "done").write_text(stamp(iso, event, folder))
    return len(shown), len(lines)


def worker(number, iso, out, todo, results):
    home = out / "_run" / str(number)
    shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True)
    game, event = None, None
    while True:
        event = todo.get()
        if event is None:
            break
        for attempt in range(2):
            begun = time.time()
            try:
                if game is None:
                    game = Tour(iso, str(home))
                    game.prepare((home / "new_game.ppst").resolve())
                found = play_event(game, iso, event, out / "ev" / f"{event:03d}")
                results.put((event, "", *found, time.time() - begun))
                break
            except Exception:
                (home / f"error_{event}.txt").write_text(traceback.format_exc(), encoding="utf-8")
                if game:
                    game.run.close()
                game = None
                if attempt:
                    results.put((event, traceback.format_exc(limit=1).splitlines()[-1], 0, 0, 0))
    if game:
        game.run.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("events", nargs="*", type=int)
    ap.add_argument("--iso", default=ROOT / "build" / "nugacel_en.iso")
    ap.add_argument("--out", default=ROOT / "work" / "qa" / "tour")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--fresh", action="store_true", help="play events again even when nothing changed")
    ap.add_argument("--check", action="store_true", help="only name the events that would be played; exit 1 if any")
    args = ap.parse_args()
    iso, out =str(Path(args.iso).resolve()), Path(args.out).resolve()
    events = args.events or regen.event_ids(iso)
    todo = []
    for event in events:
        done = out / "ev" / f"{event:03d}" / "done"
        if args.fresh or not done.is_file() or done.read_text() != stamp(iso, event, done.parent):
            todo.append(event)
    if args.check:
        print(f"tour: {len(todo)} of {len(events)} events are not played on this image as it is", *todo[:20])
        return 1 if todo else 0
    # the longest events first, so that no worker ends alone with one
    todo.sort(key=lambda e: -len(script_lines(iso, e)))
    print(f"{len(todo)} of {len(events)} events to play", flush=True)
    queue, results, failed = mp.Queue(), mp.Queue(), []
    jobs = min(args.jobs, len(todo))
    for item in todo + [None] * jobs:
        queue.put(item)
    crew = [mp.Process(target=worker, args=(n, iso, out, queue, results)) for n in range(jobs)]
    for p in crew:
        p.start()
    for n in range(len(todo)):
        event, error, shown, total, seconds = results.get()
        print(f"{n + 1}/{len(todo)} event {event}: {error or f'{shown} of {total} lines'} ({seconds:.0f} s)", flush=True)
        if error:
            failed.append(event)
    for p in crew:
        p.join()
    missed = [(e, row) for e in events for f in [out / "ev" / f"{e:03d}" / "missed.tsv"] if f.is_file()
              for row in f.read_text(encoding="utf-8").splitlines()]
    (out / "missed.tsv").write_text("".join(f"ev{e}:{row}\n" for e, row in missed), encoding="utf-8")
    print(f"{len(failed)} events failed {failed}; {len(missed)} lines never shown, listed in {out / 'missed.tsv'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

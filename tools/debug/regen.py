"""Reach every scene from a cold boot, prove it, and keep a savestate and a proof shot of each.
usage: python -X utf8 tools/debug/regen.py [tools/debug/scenes.tsv] [--iso ISO] [--only REGEX] [--jobs N] [--resume]
                                           [--work DIR] [--log]

scenes.tsv columns: name, from, saves, route, need.
  from   boot | warp CAT NUM (see warp.py) | the name of another scene, whose savestate this one starts from
  saves  a scene whose memory stick (the save it wrote) seeds this one, or -
  route  presses from there; (a,b)*N repeats steps N times, $X is a macro defined by a "@X<TAB>route" line,
         "poke *999ef3c+54=1869f" writes to the running game's data (docs/re/debug.md)
  need   names that must be in the engine's heap (menu_shop_window ...), "script" for a warp's script, or -
Every member of 05_Event.uni is also a scene (event_NNN), generated from the ISO under test.
Writes work/states/NAME.ppst, work/qa/scenes/NAME.png and work/qa/scenes/results.tsv; exit 1 if any scene fails."""
import argparse
import concurrent.futures as cf
import gzip
import re
import shutil
import struct
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE))
sys.path.append(str(HERE.parent))
sys.path.append(str(HERE.parent / "recon"))
import gamemem
import iso9660
import stcmdis
import textlog
import uni
import warp

psp = gamemem.psp

ROOT = HERE.parents[1]
STATES = ROOT / "work" / "states"
SCENES = ROOT / "work" / "qa" / "scenes"
HEAP = (0x08C80000, 0x0A000000)   # above the EBOOT image: names found here belong to live objects and loaded scripts
EVENT_PAGES = 14                  # pages pressed at most before an event scene counts as not reached
ENGINE_NAMES = re.compile(rb"(?:menu_|btl_|WIN|Mk|SS1|WorldMap|event_|Event)[A-Za-z0-9_]{2,40}")


def read_member(iso, archive, member):
    """Member `member` of a .uni archive inside the ISO, reading only the header and that member."""
    path = "/PSP_GAME/USRDIR/Data/" + archive
    with open(iso, "rb") as f:
        start = next(lba for p, lba, _, _ in iso9660.listing(f) if p == path) * 2048
        f.seek(start)
        off = 0xA000
        for ident, count in uni.table(f.read(0xA000), 0xA000):
            if ident == member:
                f.seek(start + off)
                return f.read(count * uni.SECTOR)
            off += count * uni.SECTOR
    raise ValueError(f"{archive}: no member {member}")


def event_ids(iso):
    path = "/PSP_GAME/USRDIR/Data/05_Event.uni"
    with open(iso, "rb") as f:
        start = next(lba for p, lba, _, _ in iso9660.listing(f) if p == path) * 2048
        f.seek(start)
        return [ident for ident, _ in uni.table(f.read(0xA000), 0xA000)]


def script_proof(iso, cat, num):
    """Bytes that are in RAM once the script is loaded: its longest string, else a slice of its code."""
    if cat == warp.EVENT:
        blob = read_member(iso, "05_Event.uni", num)
        _, off, size = struct.unpack_from("<III", blob, 8)
        script = blob[off:off + size]
    else:
        blob = read_member(iso, "01_Minku_gz.uni", num)
        data = gzip.decompress(blob) if blob[:2] == b"\x1f\x8b" else blob
        script = data[data.index(b"STCM2L"):]
    texts = [raw.split(b"\0")[0] for *_, block in stcmdis.walk(script) for _, raw in stcmdis.blocks(block)]
    longest = max(texts, key=len, default=b"")
    return longest if len(longest) > 12 else script[len(script) // 2:len(script) // 2 + 64]


def expand(route, macros):
    for name, value in macros.items():
        route = route.replace("$" + name, value)
    steps = []
    for step in route.split(";"):
        m = re.fullmatch(r"\((.*)\)\*(\d+)", step.strip())
        steps.append(";".join([m.group(1).replace(",", ";")] * int(m.group(2))) if m else step.strip())
    return ";".join(s for s in steps if s and s != "-")


def load_scenes(path, iso):
    scenes, macros = {}, {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cells = line.split("\t")
        if cells[0].startswith("@"):
            macros[cells[0][1:]] = cells[1]
            continue
        if len(cells) != 5:
            raise ValueError(f"{path}: {len(cells)} columns, not 5: {line!r}")
        name, start, saves, route, need = cells
        scenes[name] = dict(name=name, start=start, saves=saves, route=expand(route, macros), need=need)
    for ident in event_ids(iso):
        name = f"event_{ident:03d}"
        scenes[name] = dict(name=name, start=f"warp {warp.EVENT} {ident}", saves="-", route="", need="script",
                            pages=EVENT_PAGES)
    return scenes


def dependencies(scene, scenes):
    start = scene["start"]
    found = [] if start == "boot" or start.startswith("warp ") else [start]
    if scene["saves"] != "-":
        found.append(scene["saves"])
    missing = [d for d in found if d not in scenes]
    if missing:
        raise ValueError(f"{scene['name']}: no scene {missing}")
    return found


def heap(game):
    return b"".join(game.read(a, min(0x100000, HEAP[1] - a)) for a in range(HEAP[0], HEAP[1], 0x100000))


def open_game(iso, out, state, memstick):
    """A headless run; two tries, since parallel starts can pick the same debugger port."""
    try:
        return warp.Warp(iso, out, state=state, memstick=str(memstick))
    except RuntimeError as exc:
        if "debugger port" not in str(exc):
            raise
        return warp.Warp(iso, out, state=state, memstick=str(memstick))


def run_scene(scene, iso, log=False):
    """(name, failure or "", engine names found). `log` writes the strings it draws to _run/NAME/text.tsv."""
    name, start = scene["name"], scene["start"]
    out = SCENES / "_run" / name
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    memstick = out / "memstick"
    if scene["saves"] != "-":
        shutil.copytree(SCENES / "_run" / scene["saves"] / "memstick", memstick)
    state = None if start == "boot" or start.startswith("warp ") else STATES / f"{start}.ppst"
    target = STATES / f"{name}.ppst"
    shot = SCENES / f"{name}.png"
    target.unlink(missing_ok=True)
    shot.unlink(missing_ok=True)
    found = ""
    try:
        proof, loaded = None, False
        with open_game(iso, out, state, memstick) as g:
            if start.startswith("warp "):
                cat, num = map(int, start.split()[1:])
                g.warp(cat, num)
                if scene["need"] == "script":
                    proof = script_proof(iso, cat, num)
            if log:
                texts = textlog.Log(g)
            for step in scene["route"].split(";") if scene["route"] else []:
                g.step(step)
                # a flow script may hand over and be unloaded before the route ends: look after each step
                if proof and not loaded:
                    loaded = proof in heap(g)
            if "pages" in scene:
                for _ in range(scene["pages"]):
                    g.play("144 -")
                    png = g.shot("page.png")
                    if not psp.blank(png) and proof in heap(g):
                        break
                    g.play("6 circle")
            ram = heap(g)
            png = g.shot("end.png")
            found = " ".join(sorted({m.group().decode() for m in ENGINE_NAMES.finditer(ram)}))
            if scene["need"] == "script":
                if not loaded and proof not in ram:
                    return name, "script not loaded", found
            elif scene["need"] != "-":
                missing = [n for n in scene["need"].split() if n.encode() + b"\0" not in ram]
                if missing:
                    return name, "not in the heap: " + " ".join(missing), found
            if psp.blank(png):
                return name, "blank screen", found
            shutil.copyfile(png, shot)
            if log:
                (out / "text.tsv").write_text(texts.text(), encoding="utf-8")
                g.run.ws.call("cpu.breakpoint.remove", address=textlog.TEXT_SET)
            g.run.save_state(str(target))
    except Exception as exc:   # one broken scene must not stop the other 250
        (out / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        return name, repr(exc), found
    return name, "", found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tsv", nargs="?", default=HERE / "scenes.tsv")
    ap.add_argument("--iso", default=ROOT / "build" / "nugacel_en.iso")
    ap.add_argument("--only", help="run the scenes matching this regex, and what they start from")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--resume", action="store_true", help="skip scenes whose state is newer than the ISO")
    ap.add_argument("--work", help="folder for states/ and scenes/ instead of work/ and work/qa/ (other builds)")
    ap.add_argument("--log", action="store_true", help="log every string drawn: scenes/text.tsv (textlog.py)")
    args = ap.parse_args()
    if args.work:
        global STATES, SCENES
        STATES, SCENES = Path(args.work) / "states", Path(args.work) / "scenes"
    iso = str(Path(args.iso).resolve())
    scenes = load_scenes(args.tsv, iso)
    wanted = [n for n in scenes if not args.only or re.search(args.only, n)]
    for name in wanted:   # grows while iterating: pull in what each one starts from
        wanted += [d for d in dependencies(scenes[name], scenes) if d not in wanted]
    STATES.mkdir(parents=True, exist_ok=True)
    SCENES.mkdir(parents=True, exist_ok=True)

    results, done = {}, set()
    if args.resume:
        stamp = Path(iso).stat().st_mtime
        for name in wanted:
            state = STATES / f"{name}.ppst"
            if state.exists() and state.stat().st_mtime > stamp and (SCENES / f"{name}.png").exists():
                done.add(name)
    pending = [n for n in wanted if n not in done]
    retried = set()
    with cf.ThreadPoolExecutor(args.jobs) as pool:
        running = {}
        while pending or running:
            for name in list(pending):
                deps = dependencies(scenes[name], scenes)
                failed = [d for d in deps if results.get(d, ("",))[0]]
                if failed:
                    results[name] = (f"needs {failed[0]}", "")
                    pending.remove(name)
                elif all(d in done for d in deps):
                    running[pool.submit(run_scene, scenes[name], iso, args.log)] = name
                    pending.remove(name)
            if not running:
                if pending:
                    raise ValueError(f"scenes start from each other: {pending}")
                break
            finished, _ = cf.wait(running, return_when=cf.FIRST_COMPLETED)
            for future in finished:
                name, failure, found = future.result()
                del running[future]
                if failure and name not in retried:   # one retry: a busy machine can drop a press or an emulator
                    print(f"retry {name}: {failure}", flush=True)
                    retried.add(name)
                    pending.append(name)
                    continue
                results[name] = (failure, found)
                if not failure:
                    done.add(name)
                print(f"{len(done)}/{len(wanted)} {name} {failure or 'ok'}", flush=True)

    rows = [f"{n}\t{f or 'ok'}\t{found}\n" for n, (f, found) in sorted(results.items())]
    (SCENES / "results.tsv").write_text("".join(rows), encoding="utf-8")
    if args.log:
        logs = ((n, SCENES / "_run" / n / "text.tsv") for n in sorted(results))
        (SCENES / "text.tsv").write_text("".join(f"{n}\t{line}" for n, p in logs if p.exists() for line in
                                                 p.read_text(encoding="utf-8").splitlines(True)), encoding="utf-8")
    bad = {n: f for n, (f, _) in results.items() if f}
    print(f"{len(done)} of {len(wanted)} scenes reached, {len(bad)} failed: {bad if len(bad) < 30 else list(bad)[:30]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

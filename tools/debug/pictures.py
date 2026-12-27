"""See every redrawn texture (gfx/*.tsv) drawn by the game, each label on a zoomed crop.
usage: python -X utf8 tools/debug/pictures.py [HOST..] [--iso ISO] [--jp] [--out DIR] [--states DIR] [--jobs N] [--probe]

picture_hosts.tsv: host, scene, route, archive, members, instead. A host plays `route` from the scene's state; `members`
is a regex of the member numbers of `archive` (3 = 03_cg) whose loading (0x08824C34) is answered with the redrawn
members of the same archive that `instead` (a regex) allows. Each number the game asks for gets another one, and the
state is loaded again until all were handed out. Without an archive the host is just a scene to look at (a "reload" step
starts it over, `[1-7:poke X=~,look]` goes through the hex values 1 to 7); --scenes does that with every scene of
scenes.tsv and presses each button once. After the
route, and at every "look" step in it, the display lists of a frame tell which redrawn textures are on the screen and
where (gelog.py).
Out (work/qa/pictures): HOST/NNN.png the frames, HOST/seen.tsv (texture, place in gfx/, text, frame, x,y,w,h),
HOST/loads.tsv (archive, member the game asked for).
`--probe` prints what the route loads. pictures.py --report lists the labels no host has shown yet; a picture that an
event of the tour loads (work/qa/tour/ev/*/loads.tsv) counts as seen there."""
import argparse
import re
import shutil
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path += [str(HERE), str(HERE.parent)]
import gelog
import gfx
import regen
import warp

ROOT = HERE.parents[1]
ARCHIVES = {1: "01_Minku_gz", 3: "03_cg_gz", 6: "06_Taka_gz", 7: "07_Fuzzy_gz", 8: "08_cg_stand_gz",
            11: "11_Effect_gz", 13: "13_memory_gz"}
UNSHOWN = ROOT / "docs" / "labels_unshown.tsv"       # texture id, label (* = all), why nothing can draw it
PRESSES = "look;" + ";".join(f"reload;6 {button};90 -;look" for button in (     # a scene, and what each button brings up
    "circle", "triangle", "square", "start", "select", "ltrigger", "rtrigger", "up", "down", "left", "right"))
SOLID_SHOTS = 5           # frames kept of a texture drawn in 3D: an effect grows and fades


def members(archive):
    """{member number: [redrawn texture ids]} of an archive."""
    out = {}
    rows = gfx.rows()
    for line in (ROOT / "work" / "art" / ARCHIVES[archive] / "index.tsv").read_text(encoding="utf-8").splitlines():
        key, member = line.split("\t")[:2]
        if key in rows:
            out.setdefault(int(member), []).append(key)
    return out


def sweep(route):
    """`[2-a:poke X=~,look]` written out for every value from 2 to a (hex) in the place of `~`."""
    def one(m):
        steps = ",".join(m[4].replace("~", f"{n:x}") for n in range(int(m[2], 16), int(m[3], 16) + 1))
        return m[1] + (steps if m[1] in ("(", ",") else steps.replace(",", ";"))
    return re.sub(r"(^|[;,(])\[(\w+)-(\w+):([^\]]*)\]", one, route)


def play_host(host, names, args):
    name, scene, route, archive, wanted, instead = host
    out = Path(args.out) / name
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    state = str((Path(args.states) / f"{scene}.ppst").resolve())
    art = members(int(archive)) if archive and not args.probe else {}
    queue = [m for m in sorted(art) if re.fullmatch(instead or ".*", str(m))]
    given, rows, seen, loads, never, solid = {}, [], set(), [], [], {}

    def request(g):
        """Answer the game's wish for a member with the next one of the queue."""
        asked = g.regs()["a1"], g.regs()["a2"]
        loads.append(asked)
        if archive and asked[0] == int(archive) and re.fullmatch(wanted, str(asked[1])):
            if asked not in given and queue:
                given[asked] = queue.pop(0)
            if asked in given:
                g.set_reg("a2", given[asked])

    with regen.open_game(str(Path(args.iso).resolve()), out, state, out / "memstick") as game:
        frame = 0

        def look(always=False):
            nonlocal frame
            found = gelog.drawn(game, names)
            fresh = [row for row in gelog.labels(names, found) if row[2] and row[1] not in seen]
            wrong = [key for key in found if key.startswith("JP:")]
            for key, places in found.items():      # battle effects are quads in 3D: the whole frame shows them, a few times
                if not places and key in names.rows and solid.get(key, 0) < SOLID_SHOTS:
                    solid[key] = solid.get(key, 0) + 1
                    fresh += [(key, row[0], row[3], (0, 0, 480, 272)) for row in names.rows[key] if row[3]]
            if fresh or wrong or frame == 0 or always:
                shot = f"{frame:03d}.png"
                game.shot(shot)
                frame += 1
                seen.update(row[1] for row in fresh)
                rows.extend(f"{key}\t{where}\t{text}\t{shot}\t{','.join(map(str, box))}\n"
                            for key, where, text, box in fresh)
                rows.extend(f"{key}\t\tNOT REDRAWN\t{shot}\t0,0,480,272\n" for key in wrong)
                (out / "seen.tsv").write_text("".join(rows), encoding="utf-8")   # a run that breaks off keeps its part
            return set(found)

        game.breakpoint(warp.LOADER, request)
        while True:
            found = set()
            for step in regen.expand(sweep(route), {}).split(";"):
                if step.strip() == "look":
                    found |= look()
                elif step.strip() == "reload":
                    game.reload(state)
                elif step.strip():
                    game.step(step)
            found |= look(always=bool(art) and "look" not in route)
            never += [m for m in given.values() if not found & set(art[m])]
            if not queue:
                break
            if not given:
                raise RuntimeError(f"the route loads none of {wanted}: {list(dict.fromkeys(loads))}")
            given.clear()
            game.reload(state)
    (out / "loads.tsv").write_text("".join(f"{a}\t{m}\n" for a, m in dict.fromkeys(loads)), encoding="utf-8")
    if args.probe:
        print(name, "loads", list(dict.fromkeys(loads)), flush=True)
    return f"{len(seen)} labels in {frame} frames" + (f"; never drawn: {never}" if never else "")


def in_events(rows, tour=ROOT / "work" / "qa" / "tour" / "ev"):
    """{texture id: frame} of the redrawn pictures that events load, with the first frame after the load."""
    of = {(archive, member): keys for archive in ARCHIVES for member, keys in members(archive).items()}
    found = {}
    for log in sorted(Path(tour).glob("*/loads.tsv")):
        for line in log.read_text(encoding="utf-8").splitlines():
            shot, archive, member = line.split("\t")
            for key in of.get((int(archive), int(member)), ()):
                frame = log.parent / f"{shot}.png"
                if key in rows and int(archive) in (3, 8) and frame.is_file():
                    found.setdefault(key, frame)
    return found


def report(args):
    rows = gelog.marked_rows()
    seen = {line.split("\t")[1] for p in Path(args.out).glob("*/seen.tsv")
            for line in p.read_text(encoding="utf-8").splitlines()}
    waived = {tuple(line.split("\t")[:2]) for line in UNSHOWN.read_text(encoding="utf-8").splitlines()
              if line and line[0] != "#"}
    events = in_events(rows)
    left = {}
    for key, labels in rows.items():
        for where, _, _, text, _ in labels:
            if text and where not in seen and key not in events and not waived & {(key, "*"), (key, text)}:
                left.setdefault(key, []).append(f"{where} {text}")
    for key, labels in sorted(left.items(), key=lambda kv: kv[1][0]):
        print(key, len(labels), "of", sum(bool(r[3]) for r in rows[key]), "|", " | ".join(labels)[:150])
    total = len({r[0] for labels in rows.values() for r in labels if r[3]})
    print(f"{total - len({w.split()[0] for ls in left.values() for w in ls})} of {total} labels seen")
    return 1 if left else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hosts", nargs="*")
    ap.add_argument("--iso", default=ROOT / "build" / "nugacel_en.iso")
    ap.add_argument("--out", default=ROOT / "work" / "qa" / "pictures")
    ap.add_argument("--states", default=ROOT / "work" / "states")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--jp", action="store_true", help="the ISO is the dump")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--scenes", action="store_true", help="look at every scene of scenes.tsv instead (scene_NAME)")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    if args.report:
        return report(args)
    table = [(line.split("\t") + [""] * 6)[:6]
             for line in (HERE / "picture_hosts.tsv").read_text(encoding="utf-8").splitlines()
             if line and line[0] != "#"]
    if args.scenes:
        rows = (HERE / "scenes.tsv").read_text(encoding="utf-8").splitlines()
        table = [[f"scene_{name}", name, PRESSES, "", "", ""] for name in (row.split("\t")[0] for row in rows)
                 if name and name[0] not in "#@" and (Path(args.states) / f"{name}.ppst").is_file()]
    if unknown := set(args.hosts) - {row[0] for row in table}:
        ap.error(f"no host {sorted(unknown)}")
    names, failed = gelog.Names(args.jp), 0

    def run(host):
        try:
            return host[0], play_host(host, names, args), False
        except Exception as exc:
            (Path(args.out) / host[0] / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
            return host[0], repr(exc), True

    with ThreadPoolExecutor(args.jobs) as pool:
        for name, result, bad in pool.map(run, [row for row in table if not args.hosts or row[0] in args.hosts]):
            failed += bad
            print(f"{name}: {result}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

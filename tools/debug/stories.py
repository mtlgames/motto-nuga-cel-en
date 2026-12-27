"""Read the gallery's side stories page by page: one shot per page, and the lines the engine was given.
usage: python -X utf8 tools/debug/stories.py [STORY..] [--iso ISO] [--states DIR] [--out DIR]

Starts from the gallery_sidestory scene's state; STORY is the row of its list (0, 1). Out (work/qa/stories):
STORY/PPP.png and STORY/lines.txt, every drawn line once. Exit 1 when a story stops before its last page."""
import argparse
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path += [str(HERE), str(HERE.parent)]
import regen
import textlog

ROOT = HERE.parents[1]
PAGE = re.compile(rb"(\d+)/(\d+)")


def read(story, args):
    out = Path(args.out) / str(story)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    state = str((Path(args.states) / "gallery_sidestory.ppst").resolve())
    lines, page, last = [], 0, None
    with regen.open_game(str(Path(args.iso).resolve()), out, state, out / "memstick") as game:
        log = textlog.Log(game)
        game.play("6 right;30 -;" * story + "6 circle;400 -")
        before = None
        for _ in range(1200):
            for _, _, window, raw in log.rows:
                if window == "SyusetuTxtWin":
                    now = PAGE.search(raw)
                    lines += re.sub(rb"#[A-Z][A-Za-z]*\[[^\]]*\]", b"", raw).split(b"#n")
                    if now:
                        page, last = int(now[1]), int(now[2])
            log.rows.clear()
            log.seen.clear()
            shot = Path(game.shot(f"{page:03d}.png")).read_bytes()      # the last one of a page stays: whole by then
            if shot != before:
                before = shot
                game.play("40 -")        # still typing, or a new page
            elif page == last:
                break
            else:
                game.play("6 circle;24 -")
    (out / "lines.txt").write_text("".join(f"{line.decode('cp932', 'replace')}\n" for line in dict.fromkeys(lines)),
                                   encoding="utf-8")
    print(f"story {story}: {len(list(out.glob('[0-9]*.png')))} shots, page {page} of {last}", flush=True)
    return page == last


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stories", nargs="*", type=int)
    ap.add_argument("--iso", default=ROOT / "build" / "nugacel_en.iso")
    ap.add_argument("--states", default=ROOT / "work" / "states")
    ap.add_argument("--out", default=ROOT / "work" / "qa" / "stories")
    args = ap.parse_args()
    return 0 if all([read(story, args) for story in args.stories or (0, 1)]) else 1


if __name__ == "__main__":
    sys.exit(main())

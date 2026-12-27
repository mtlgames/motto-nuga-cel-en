"""Was everything seen in the emulator, and is it right? python -X utf8 tools/check_phase8.py [--no-build]

Exit 1 with the reasons if not. The tours themselves are recorded in work/qa/ (docs/re/debug.md says how to run them);
this proves that they belong to the image as it builds now:
- check.py whole: tests, lint, width gate, graphics rows, the English build, and the image read back (--no-build leaves
  the build and the read-back out);
- smoke: the built image boots from cold and draws (emu.py --smoke);
- tour.py --check: every event was played on these scripts, pictures and engine;
- cover.py: every string was drawn whole by the game, or docs/text_unshown.tsv says why nothing can draw it;
- pictures.py --report: every redrawn label was drawn by the game, or docs/labels_unshown.tsv says why it can't be;
- docs/centred.tsv: choices and centred boxes are centred (inkbox.py);
- qa_gate.py: every contact sheet (dialogue, choices, menus, tables, side stories, labels, stress cases) has a current
  verdict from a read-only reviewer, and was made on this image;
- every line of docs/polish.md is ticked."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import check
import check_rom
from skill import SKILL

ROOT = Path(__file__).resolve().parents[1]
ISO = "build/nugacel_en.iso"
SMOKE = [f"{SKILL}/scripts/emu.py", ISO, "--out", "work/qa/smoke", "--route", "tools/routes/boot.txt", "--smoke"]
GATE = [f"{SKILL}/scripts/qa_gate.py", "check", "work/qa/manifest.tsv", "work/qa/verdicts"]
SEEN = [["tools/tour.py", "--check", "--iso", ISO], ["tools/cover.py"], ["tools/debug/pictures.py", "--report"], GATE]
CENTRED = ROOT / "docs" / "centred.tsv"


def centred():
    """docs/centred.tsv: picture under work/qa, x,y,w,h, inkbox.py options, what it is."""
    rows = [line.split("\t") for line in CENTRED.read_text(encoding="utf-8").splitlines()
            if line and not line.startswith("#")]
    steps = [[f"{SKILL}/scripts/inkbox.py", f"work/qa/{shot}", box, *options.split()] for shot, box, options, _ in rows]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(check.run, steps))
    wrong = [f"centred box {what}: {done.stdout.strip()}" for (*_, what), done in zip(rows, results) if done.returncode]
    print(f"== {len(rows)} centred boxes, {len(wrong)} off centre")
    return wrong if rows else ["docs/centred.tsv lists no box"]


def main():
    build = "--no-build" not in sys.argv
    check_rom.check()
    failed = check.main(image=build)
    failed += check.together([SMOKE, *SEEN])
    failed += centred()
    open_lines = [line for line in (ROOT / "docs/polish.md").read_text(encoding="utf-8").splitlines()
                  if line.startswith("- [ ]")]
    if open_lines:
        failed.append(f"docs/polish.md: {len(open_lines)} lines not ticked")
    for name in failed:
        print("FAILED:", name)
    if not failed:
        print("phase 8: all checks pass" if build else "phase 8: all checks pass, but the build was left out")
    return 1 if failed else 0


if __name__ == "__main__":
    if set(sys.argv[1:]) - {"--no-build"}:
        sys.exit(__doc__)
    sys.exit(main())

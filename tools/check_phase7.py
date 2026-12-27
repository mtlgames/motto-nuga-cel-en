"""Is everything inserted and in order? python -X utf8 tools/check_phase7.py (exit 1 with the reasons if not)

- check.py: tests, `batches.py lint` (control codes too), the width gate and the graphics rows;
- the English build (graphics and movies through it), then `romdiff.py` over the dump and the build: nothing changed
  but the files the build means to replace, their directory records, the volume size and what is appended;
- the re-encoded movies hold to the originals' layout (`movies.py check`);
- every line of docs/polish.md is ticked."""
import re
import subprocess
import sys
from pathlib import Path

import build
import iso9660

ROOT = Path(__file__).resolve().parents[1]
# the files the build replaces (patterns for a whole path on the disc)
CHANGES = [re.escape(build.EBOOT), re.escape(build.SFO), re.escape(build.PIC1), r"/PSP_GAME/USRDIR/Data/\w+\.uni",
           r"/PSP_GAME/USRDIR/Data/Movie/000[2-5]\.pmf"]


def run(*step):
    print("==", " ".join(step), flush=True)
    # DEVNULL: under a harness our own stdin can be an invalid handle, which a child cannot inherit
    return subprocess.run([sys.executable, "-X", "utf8", *step], cwd=ROOT, stdin=subprocess.DEVNULL).returncode


def allowed():
    """The ranges of the dump the build may write, as romdiff.py takes them."""
    with open(build.ROM, "rb") as f:
        files = iso9660.listing(f)
    ranges = [(16 * 2048 + 80, 16 * 2048 + 88)]                       # the volume size
    for path, lba, size, record in files:
        if any(re.fullmatch(p, path) for p in CHANGES):
            ranges.append((record + 2, record + 18))                  # where the file is and how long
            ranges.append((lba * 2048, lba * 2048 + -(-size // 2048) * 2048))
    ranges.append((build.ROM.stat().st_size, build.OUT.stat().st_size))
    return [f"{lo:X}-{hi - 1:X}" for lo, hi in ranges if hi > lo]


def main():
    failed = [name for name, code in (("check.py", run("tools/check.py")), ("build.py", run("tools/build.py"))) if code]
    if "build.py" not in failed:
        if run("tools/romdiff.py", str(build.ROM), str(build.OUT), *allowed()):
            failed.append("romdiff.py")
    if run("tools/movies.py", "check"):
        failed.append("movies.py check")
    open_lines = [line for line in (ROOT / "docs/polish.md").read_text(encoding="utf-8").splitlines()
                  if line.startswith("- [ ]")]
    if open_lines:
        failed.append(f"docs/polish.md: {len(open_lines)} lines not ticked")
    print("FAILED: " + ", ".join(failed) if failed else "phase 7: all checks pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

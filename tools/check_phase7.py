"""Is everything inserted and in order? python -X utf8 tools/check_phase7.py (exit 1 with the reasons if not)

- check.py: tests, `batches.py lint` (control codes too), the width gate and the graphics rows;
- the English build (graphics and movies through it), then `verify.py` reads the image back: only intended bytes and
  leaves changed, every string at its place, no Japanese left without a reason;
- the movies in the image hold to the originals' layout and show the English (`movies.py check`);
- every line of docs/polish.md is ticked."""
import subprocess
import sys
from pathlib import Path

import build

ROOT = Path(__file__).resolve().parents[1]


def run(*step):
    print("==", " ".join(step), flush=True)
    # DEVNULL: under a harness our own stdin can be an invalid handle, which a child cannot inherit
    return subprocess.run([sys.executable, "-X", "utf8", *step], cwd=ROOT, stdin=subprocess.DEVNULL).returncode


def main():
    failed = [name for name, code in (("check.py", run("tools/check.py")), ("build.py", run("tools/build.py"))) if code]
    if "build.py" not in failed:
        for script, *args in (("verify.py",), ("movies.py", "check")):
            if run(f"tools/{script}", *args, str(build.OUT)):
                failed.append(script)
    open_lines = [line for line in (ROOT / "docs/polish.md").read_text(encoding="utf-8").splitlines()
                  if line.startswith("- [ ]")]
    if open_lines:
        failed.append(f"docs/polish.md: {len(open_lines)} lines not ticked")
    print("FAILED: " + ", ".join(failed) if failed else "phase 7: all checks pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

"""The repo's check: python -X utf8 tools/check.py [--quick | --staged]. Exit 1 on any failure.

- source: the tests, `batches.py lint`, the width gate, the graphics rows;
- image: the English build, then `verify.py` (only intended bytes changed, every string at its place, no Japanese left
  without a reason) and `movies.py check` read it back. Skipped where the dump is not in rom/.

--quick leaves the image out. --staged (the pre-commit hook) does so when nothing staged goes into the image.
check_phase7.py calls main() too, so there is one list of steps."""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTEST = ["-m", "pytest", "-q", "-p", "no:cacheprovider"]
SLOW_TESTS = [["tests/test_identity.py"], ["tests/test_text.py", "tests/test_verify.py"]]    # side by side, then the rest
SOURCE = [*([*PYTEST, *files] for files in SLOW_TESTS),
          [*PYTEST, "tests", *(f"--ignore={file}" for files in SLOW_TESTS for file in files)],
          ["tools/batches.py", "lint"], ["tools/fit.py"], ["tools/gfx.py", "check"]]
BUILD = ["tools/build.py"]
IMAGE = [["tools/verify.py"], ["tools/movies.py", "check", "build/nugacel_en.iso"]]
IN_IMAGE = re.compile(r"(tools/[^/]+\.(py|tsv)|script/.*|gfx/.*|movies/.*|fonts/.*|rom\.sha1|requirements\.txt)")


def run(step):
    # DEVNULL: under a harness our own stdin can be an invalid handle, which a child cannot inherit
    return subprocess.run([sys.executable, "-X", "utf8", *step], cwd=ROOT, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                          errors="replace")


def together(steps):
    """Runs the steps side by side and prints what they said. The names of those that failed."""
    with ThreadPoolExecutor(len(steps)) as pool:
        results = list(zip(steps, pool.map(run, steps)))
    for step, done in results:
        print(f"== {' '.join(step)}\n{done.stdout.strip()}", flush=True)
    return [" ".join(step) for step, done in results if done.returncode]


def staged_in_image():
    names = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=ROOT, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", check=True).stdout.splitlines()
    return any(IN_IMAGE.fullmatch(name) for name in names)


def main(image=True):
    """Runs the check; the names of the steps that failed."""
    if image and not any((ROOT / "rom").glob("*.iso")):
        print("no dump in rom/: the image is not built or checked")
        image = False
    failed = together([*SOURCE, BUILD] if image else SOURCE)
    if image and " ".join(BUILD) not in failed:
        failed += together(IMAGE)
    return failed


if __name__ == "__main__":
    if set(sys.argv[1:]) - {"--quick", "--staged"}:
        sys.exit(__doc__)
    wrong = main("--quick" not in sys.argv and ("--staged" not in sys.argv or staged_in_image()))
    for name in wrong:
        print("FAILED:", name)
    sys.exit(bool(wrong))
